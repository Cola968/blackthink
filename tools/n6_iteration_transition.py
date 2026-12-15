#!/usr/bin/env python3
"""Find adjudicated good-to-gross changes across completed search iterations.

Input is normalized JSONL. One iteration record per completed root iteration:
  {"run_id":"case13-H512-25k","case_id":"13","net":"H512",
   "budget":25000,"depth":6,"nodes":10000,"bestmove":"b7g7",
   "score":{"cp":551},"pv":["b7g7",...],"completed":true}

Optional root-event JSONL records are joined only on run_id/depth/move. All
inputs are observations; this tool does not infer a cause or call an unknown
move correct. See README.md for the trace contract and provenance limits.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows = []
    with Path(path).open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {e}") from e
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_no}: expected JSON object")
            rows.append(row)
    return rows


def _validate_iteration(row: dict[str, Any], index: int) -> None:
    required = ("run_id", "case_id", "net", "budget", "depth", "nodes", "bestmove")
    missing = [key for key in required if key not in row]
    if missing:
        raise ValueError(f"iteration row {index}: missing {', '.join(missing)}")
    if row.get("completed") is not True:
        raise ValueError(f"iteration row {index}: only explicitly completed iterations are accepted")
    if not isinstance(row["depth"], int) or row["depth"] < 1:
        raise ValueError(f"iteration row {index}: invalid depth")
    if not isinstance(row["nodes"], int) or row["nodes"] < 0:
        raise ValueError(f"iteration row {index}: invalid node count")


def _event_key(row: dict[str, Any]) -> tuple[str, int, str] | None:
    if all(k in row for k in ("run_id", "depth", "move")):
        return str(row["run_id"]), int(row["depth"]), str(row["move"])
    return None


def _trace_tokens(line: str) -> dict[str, Any]:
    parts = line.split()[4:]
    if len(parts) % 2:
        raise ValueError(f"malformed roottrace record: {line}")
    out: dict[str, Any] = {}
    for key, value in zip(parts[::2], parts[1::2]):
        out[key] = int(value) if re.fullmatch(r"-?\d+", value) else value
    return out


def parse_uci_log(text: str, *, run_id: str, case_id: str, net: str,
                  budget: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Normalize a raw UCI + RootTrace log without promoting partial depths.

    A depth is complete only if the matching opt-in RootTrace attempt ended
    with status=complete. This intentionally rejects ordinary UCI-only logs,
    whose `info depth` output does not universally promise a completed search.
    """
    attempts: list[dict[str, Any]] = []
    active: dict[str, Any] | None = None
    for line in text.splitlines():
        if not line.startswith("info string roottrace "):
            continue
        kind = line.split()[3]
        data = _trace_tokens(line)
        if kind == "begin":
            if active is not None:
                raise ValueError("nested roottrace attempts")
            active = {"start": data, "events": []}
        elif kind == "end":
            if active is None:
                raise ValueError("roottrace event outside attempt")
            active["events"].append(data)
        elif kind == "attempt":
            if active is None:
                raise ValueError("roottrace attempt end without begin")
            active["end"] = data
            attempts.append(active)
            active = None
    if active is not None:
        raise ValueError("truncated roottrace attempt")

    complete_depths = {int(a["start"]["depth"]) for a in attempts
                       if a["end"].get("status") == "complete"}
    # Keep only completed-attempt root events; aggregate repeated aspiration
    # attempts rather than pretending they are independent iterations.
    root_events = []
    for attempt in attempts:
        if attempt["end"].get("status") != "complete":
            continue
        depth = int(attempt["start"]["depth"])
        for event in attempt["events"]:
            if "move" in event:
                root_events.append({"run_id": run_id, "depth": depth, **event})

    info_by_depth: dict[int, dict[str, Any]] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[:2] != ["info", "depth"]:
            continue
        try:
            depth = int(parts[2])
        except ValueError:
            continue
        values: dict[str, Any] = {"depth": depth}
        i = 3
        while i < len(parts):
            key = parts[i]
            if key == "pv":
                values["pv"] = parts[i + 1:]
                break
            if key == "score" and i + 2 < len(parts):
                score_type, raw_score = parts[i + 1], parts[i + 2]
                if score_type in ("cp", "mate"):
                    values["score"] = {score_type: int(raw_score)}
                    i += 3
                    if i < len(parts) and parts[i] in ("lowerbound", "upperbound"):
                        values["score_bound"] = parts[i]
                        i += 1
                    continue
            if key in ("seldepth", "nodes", "nps", "hashfull", "tbhits", "time") and i + 1 < len(parts):
                if re.fullmatch(r"-?\d+", parts[i + 1]):
                    values[key] = int(parts[i + 1])
                    i += 2
                    continue
            i += 1
        if depth in complete_depths:
            info_by_depth[depth] = values

    iterations = []
    for depth, info in info_by_depth.items():
        pv = info.get("pv", [])
        if not pv:
            continue
        row = {"run_id": run_id, "case_id": str(case_id), "net": net,
               "budget": int(budget), "depth": depth,
               "nodes": int(info.get("nodes", 0)), "bestmove": pv[0],
               "pv": pv, "completed": True}
        if "score" in info:
            row["score"] = info["score"]
        if "score_bound" in info:
            row["score_bound"] = info["score_bound"]
        for key in ("seldepth", "nps", "hashfull", "tbhits", "time"):
            if key in info:
                row[key] = info[key]
        iterations.append(row)
    return iterations, root_events


def find_transitions(
    iterations: list[dict[str, Any]],
    verdicts: dict[str, Any],
    root_events: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Return the earliest known acceptable->gross transition per run.

    Verdict schema: {case_id: {"acceptable": [uci moves], "gross": [moves]}}.
    Unknown/unlisted moves are deliberately left unclassified. Iteration order
    is the input order; callers must preserve original engine log order.
    """
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for i, row in enumerate(iterations, 1):
        _validate_iteration(row, i)
        grouped[str(row["run_id"])].append(row)

    events: dict[tuple[str, int, str], list[dict[str, Any]]] = defaultdict(list)
    for event in root_events or []:
        key = _event_key(event)
        if key:
            events[key].append(event)

    out = []
    for run_id, rows in grouped.items():
        case_ids = {str(r["case_id"]) for r in rows}
        nets = {str(r["net"]) for r in rows}
        budgets = {int(r["budget"]) for r in rows}
        if len(case_ids) != 1 or len(nets) != 1 or len(budgets) != 1:
            raise ValueError(f"run {run_id}: mixed case/net/budget context")
        case_id = next(iter(case_ids))
        labels = verdicts.get(case_id, {})
        acceptable = set(labels.get("acceptable", []))
        gross = set(labels.get("gross", []))
        if acceptable & gross:
            raise ValueError(f"case {case_id}: move appears in both acceptable and gross labels")

        last_good = None
        for row in rows:
            move = str(row["bestmove"])
            if move in acceptable:
                last_good = row
            elif move in gross and last_good is not None:
                bad = row
                def summarize(record: dict[str, Any]) -> dict[str, Any]:
                    move = str(record["bestmove"])
                    return {
                        "depth": record["depth"], "nodes": record["nodes"],
                        "bestmove": move, "score": record.get("score"),
                        "score_bound": record.get("score_bound", "unspecified"),
                        "pv": record.get("pv", []),
                        "root_event": events.get((run_id, int(record["depth"]), move), []),
                    }
                out.append({
                    "run_id": run_id, "case_id": case_id,
                    "net": next(iter(nets)), "budget": next(iter(budgets)),
                    "transition": {"from": summarize(last_good), "to": summarize(bad)},
                    "classification": "observed_completed_iteration_transition",
                    "causal_status": "not_established",
                })
                break
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--iterations", help="normalized completed-iteration JSONL")
    p.add_argument("--uci-log", help="raw UCI log; requires matching RootTrace completion markers")
    p.add_argument("--run-id", help="run identifier required with --uci-log")
    p.add_argument("--case-id", help="case identifier required with --uci-log")
    p.add_argument("--net", help="network label required with --uci-log")
    p.add_argument("--budget", type=int, help="node budget required with --uci-log")
    p.add_argument("--verdicts", required=True, help="JSON map of officially adjudicated moves")
    p.add_argument("--root-events", help="optional root telemetry JSONL")
    p.add_argument("--output", required=True)
    args = p.parse_args()
    if args.uci_log:
        if not all((args.run_id, args.case_id, args.net, args.budget)):
            p.error("--uci-log requires --run-id, --case-id, --net, and --budget")
        iterations, parsed_root_events = parse_uci_log(
            Path(args.uci_log).read_text(encoding="utf-8"), run_id=args.run_id,
            case_id=args.case_id, net=args.net, budget=args.budget)
    else:
        if not args.iterations:
            p.error("provide --iterations or --uci-log")
        iterations, parsed_root_events = load_jsonl(args.iterations), []
    verdicts = json.loads(Path(args.verdicts).read_text(encoding="utf-8"))
    root_events = parsed_root_events + (load_jsonl(args.root_events) if args.root_events else [])
    transitions = find_transitions(iterations, verdicts, root_events)
    with Path(args.output).open("x", encoding="utf-8", newline="\n") as f:
        for result in transitions:
            f.write(json.dumps(result, sort_keys=True) + "\n")
    print(json.dumps({"runs": len({r['run_id'] for r in iterations}),
                      "transitions": len(transitions), "output": args.output}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

