#!/usr/bin/env python3
"""Compare bounded Blackthink inner-search JSONL traces.

This tool reports structural divergences only. A changed cutoff or score is not
called causal; causal claims require a controlled engine intervention and a
free-root result at the original budget.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any

REQUIRED = {"schema", "run_id", "iteration", "node_id", "position_key",
            "path", "ply", "depth", "event"}
MAX_TRACE_RECORDS = 100_000
MAX_TRACE_BYTES = 16 * 1024 * 1024
MAX_TRACE_LINE_BYTES = 64 * 1024


def load_events(path: Path, limit: int = MAX_TRACE_RECORDS,
                max_bytes: int = MAX_TRACE_BYTES) -> list[dict[str, Any]]:
    if not 1 <= limit <= MAX_TRACE_RECORDS:
        raise ValueError(f"record limit must be between 1 and {MAX_TRACE_RECORDS}")
    if not 1 <= max_bytes <= MAX_TRACE_BYTES:
        raise ValueError(f"byte limit must be between 1 and {MAX_TRACE_BYTES}")
    events: list[dict[str, Any]] = []
    total_bytes = 0
    with path.open("rb") as source:
        line_no = 0
        while True:
            raw_line = source.readline(MAX_TRACE_LINE_BYTES + 1)
            if not raw_line:
                break
            line_no += 1
            total_bytes += len(raw_line)
            if total_bytes > max_bytes:
                raise ValueError(f"{path}:{line_no}: trace exceeds byte limit {max_bytes}")
            if len(raw_line) > MAX_TRACE_LINE_BYTES:
                raise ValueError(f"{path}:{line_no}: trace record exceeds line limit {MAX_TRACE_LINE_BYTES}")
            try:
                line = raw_line.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid UTF-8: {exc}") from exc
            if not line.strip():
                continue
            if len(events) >= limit:
                raise ValueError(f"{path}:{line_no}: trace exceeds record limit {limit}")
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(event, dict):
                raise ValueError(f"{path}:{line_no}: each JSONL record must be an object")
            missing = REQUIRED - event.keys()
            if missing:
                raise ValueError(f"{path}:{line_no}: missing {sorted(missing)}")
            if not isinstance(event["schema"], int) or isinstance(event["schema"], bool) or event["schema"] != 1:
                raise ValueError(f"{path}:{line_no}: unsupported schema {event['schema']}")
            if not isinstance(event["path"], list) or not all(isinstance(m, str) for m in event["path"]):
                raise ValueError(f"{path}:{line_no}: path must be a list of UCI moves")
            for field in ("iteration", "node_id", "ply", "depth"):
                if not isinstance(event[field], int) or isinstance(event[field], bool):
                    raise ValueError(f"{path}:{line_no}: {field} must be an integer")
            for field in ("run_id", "position_key", "event"):
                if not isinstance(event[field], str):
                    raise ValueError(f"{path}:{line_no}: {field} must be a string")
            if event.get("move") is not None and not isinstance(event["move"], str):
                raise ValueError(f"{path}:{line_no}: move must be a UCI string or null")
            if event.get("tt") is not None and not isinstance(event["tt"], dict):
                raise ValueError(f"{path}:{line_no}: tt must be an object or null")
            events.append(event)
    return events


def validate_output_path(baseline: Path, candidate: Path, output: Path) -> None:
    output_path = output.resolve()
    if output_path in {baseline.resolve(), candidate.resolve()}:
        raise ValueError("output must not overwrite either input trace")


def signature(e: dict[str, Any]) -> tuple[Any, ...]:
    # IDs are local to a run and are intentionally not used for cross-run alignment.
    return (e["iteration"], tuple(e["path"]), e["position_key"], e["ply"],
            e["depth"], e["event"], e.get("move"))


def comparable(e: dict[str, Any]) -> tuple[Any, ...]:
    tt = e.get("tt") or {}
    return (e.get("decision"), e.get("score"), e.get("bound"),
            e.get("alpha"), e.get("beta"), e.get("rank"),
            e.get("reduction_initial"), e.get("reduction_final"),
            e.get("searched_depth"), e.get("extension"), e.get("singular"),
            json.dumps(e.get("history"), sort_keys=True),
            json.dumps(e.get("see"), sort_keys=True),
            tt.get("hit"), tt.get("depth"), tt.get("bound"),
            tt.get("score"), tt.get("move"), e.get("nodes_delta"))


def first_divergence(left: list[dict[str, Any]], right: list[dict[str, Any]]) -> dict[str, Any] | None:
    # Preserve record order and duplicate signatures: the same path can be visited
    # more than once after re-searches, aspiration retries, or transposition paths.
    by_signature: dict[tuple[Any, ...], deque[dict[str, Any]]] = defaultdict(deque)
    for event in right:
        by_signature[signature(event)].append(event)
    for baseline_event in left:
        key = signature(baseline_event)
        if not by_signature[key]:
            return {"signature": {"iteration": key[0], "path": list(key[1]),
                                  "position_key": key[2], "ply": key[3],
                                  "depth": key[4], "event": key[5], "move": key[6]},
                    "baseline": baseline_event, "candidate": None,
                    "kind": "missing_in_candidate",
                    "interpretation": "structural difference only; intervention required"}
        candidate_event = by_signature[key].popleft()
        if comparable(baseline_event) != comparable(candidate_event):
            return {"signature": {"iteration": key[0], "path": list(key[1]),
                                  "position_key": key[2], "ply": key[3],
                                  "depth": key[4], "event": key[5], "move": key[6]},
                    "baseline": baseline_event, "candidate": candidate_event,
                    "kind": "aligned_record_changed",
                    "interpretation": "correlation only; intervention required"}
    return None


def unmatched_signature_count(left: list[dict[str, Any]], right: list[dict[str, Any]]) -> int:
    left_counts = Counter(signature(event) for event in left)
    right_counts = Counter(signature(event) for event in right)
    return sum((left_counts - right_counts).values())


def root_position_keys(events: list[dict[str, Any]]) -> list[str]:
    # Only an unambiguous root event can establish that traces refer to the same position.
    return sorted({e["position_key"] for e in events if e["ply"] == 0 and not e["path"]})


def root_move_summary(events: list[dict[str, Any]], reference_move: str | None) -> dict[str, Any]:
    moves = [e for e in events if e["ply"] == 0 and e["event"] == "move" and e.get("move")]
    by_iteration: dict[int, list[dict[str, Any]]] = {}
    for event in moves:
        by_iteration.setdefault(event["iteration"], []).append(event)
    result: dict[str, Any] = {}
    for iteration, records in sorted(by_iteration.items()):
        records.sort(key=lambda e: (e.get("rank", 1 << 30), e.get("move", "")))
        row: dict[str, Any] = {"ordered": [e["move"] for e in records]}
        if reference_move:
            match = next((e for e in records if e.get("move") == reference_move), None)
            row["reference_move"] = match
        result[str(iteration)] = row
    return result


def summarize(events: list[dict[str, Any]], budget: int, reference_move: str | None) -> dict[str, Any]:
    prunes = Counter()
    for event in events:
        decision = str(event.get("decision", ""))
        if decision.startswith("pruned:"):
            prunes[decision.partition(":")[2]] += 1
    return {"budget_nodes": budget, "records": len(events),
            "event_counts": dict(Counter(e["event"] for e in events)),
            "prune_counts": dict(sorted(prunes.items())),
            "root_moves": root_move_summary(events, reference_move)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--baseline-budget", type=int, required=True)
    parser.add_argument("--candidate-budget", type=int, required=True)
    parser.add_argument("--reference-move", help="optional UCI move for root ordering summary")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-records", type=int, default=MAX_TRACE_RECORDS)
    parser.add_argument("--max-bytes", type=int, default=MAX_TRACE_BYTES)
    args = parser.parse_args()
    try:
        validate_output_path(args.baseline, args.candidate, args.output)
        left = load_events(args.baseline, args.max_records, args.max_bytes)
        right = load_events(args.candidate, args.max_records, args.max_bytes)
    except ValueError as exc:
        parser.error(str(exc))
    baseline_roots = root_position_keys(left)
    candidate_roots = root_position_keys(right)
    same_root_verified = len(baseline_roots) == 1 and baseline_roots == candidate_roots
    report = {"schema": 1, "claim_level": "correlation_only",
              "baseline": summarize(left, args.baseline_budget, args.reference_move),
              "candidate": summarize(right, args.candidate_budget, args.reference_move),
              "root_position_keys": {"baseline": baseline_roots, "candidate": candidate_roots},
              "same_root_verified": same_root_verified,
              "first_common_divergence": first_divergence(left, right),
              "unmatched_baseline_signatures": unmatched_signature_count(left, right),
              "unmatched_candidate_signatures": unmatched_signature_count(right, left),
              "budgets_match": args.baseline_budget == args.candidate_budget,
              "causality_warning": "Trace divergence is not proof of cause. Require verified identical root identity, matching search settings, a controlled intervention and a free-root result at the original budget. Missing or multiple root identities mean equivalence was not established; differing budgets are not a controlled comparison."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.output} (correlation only)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
