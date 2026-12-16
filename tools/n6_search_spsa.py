#!/usr/bin/env python3
"""Restartable SPSA screening for Blackthink UCI search parameters.

Each iteration plays one paired mini-match between theta+c*Delta and
theta-c*Delta using the repository's existing tools/sprt.py runner. This is
parameter screening, not an SPRT or acceptance test. Fixed-node mode is the
default; time-control mode must be explicitly selected for confirmation.

No candidate is promoted automatically. Keep the engine, network, openings,
runner, UCI options, seed and resource slot fixed for the full campaign.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


# name: initial, lower bound, upper bound, initial perturbation c, gain a
# Search-vector options. Feature toggles and clock management remain separate candidates.
DEFAULT_PARAMS: dict[str, tuple[int, int, int, int, float]] = {
    "RFPMargin": (80, 40, 140, 10, 10.0),
    "RFPDepth": (6, 4, 8, 1, 1.0),
    "NMPBase": (3, 2, 4, 1, 1.0),
    "NMPDiv": (6, 4, 8, 1, 1.0),
    "NMPMinDepth": (3, 2, 5, 1, 1.0),
    "LMRBase": (75, 50, 100, 8, 8.0),
    "LMRDiv": (225, 175, 275, 16, 16.0),
    "AspDelta": (25, 10, 60, 6, 6.0),
}
PINNED_SEARCH_OPTIONS = (
    "Futility=1", "SEEPrune=1", "HistGravity=1", "ContHist=0", "LmrHist=0",
    "CorrHist=0", "NodeTM=0", "TM07=0", "SoftTimePct=50", "Ponder=false",
)


def parse_uci_options(output: str) -> dict[str, str]:
    options: dict[str, str] = {}
    for line in output.splitlines():
        if not line.startswith("option name ") or " type " not in line:
            continue
        name, declaration = line[len("option name "):].split(" type ", 1)
        options[name] = declaration.strip()
    return options


def validate_uci_options(output: str, params=DEFAULT_PARAMS) -> None:
    if "uciok" not in output.splitlines():
        raise ValueError("engine UCI handshake did not finish with uciok")
    options = parse_uci_options(output)
    required = {"EvalFile", "Hash", "Threads", "Move Overhead"}
    required.update(option.split("=", 1)[0] for option in PINNED_SEARCH_OPTIONS)
    required.update(params)
    missing = sorted(required - options.keys())
    if missing:
        raise ValueError("engine lacks required UCI options: " + ", ".join(missing))
    for name, (initial, low, high, _, _) in params.items():
        declaration = options[name]
        if not declaration.startswith("spin "):
            raise ValueError(f"{name} is not a UCI spin option")
        default = re.search(r"\bdefault (-?\d+)\b", declaration)
        bounds = re.search(r"\bmin (-?\d+) max (-?\d+)\b", declaration)
        if not default or int(default.group(1)) != initial:
            raise ValueError(f"{name} UCI default does not match the SPSA starting point {initial}")
        if not bounds or low < int(bounds.group(1)) or high > int(bounds.group(2)):
            raise ValueError(f"{name} SPSA range [{low}, {high}] exceeds its UCI range")


def claim_draw_flag(enabled: bool) -> str:
    """Return an explicit SPRT runner flag so each campaign pins draw semantics."""
    return "--claim-draw" if enabled else "--no-claim-draw"


def probe_uci(engine: Path, params=DEFAULT_PARAMS) -> None:
    try:
        result = subprocess.run([str(engine)], input="uci\nquit\n", capture_output=True,
                                text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"UCI preflight failed: {exc}") from exc
    if result.returncode:
        raise ValueError(f"UCI preflight process returned {result.returncode}: {result.stderr[-500:]}")
    validate_uci_options(result.stdout, params)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def load_manifest(path: Path, expected: dict[str, Any]) -> dict[str, Any]:
    if path.exists():
        current = json.loads(path.read_text(encoding="utf-8"))
        for key, value in expected.items():
            if current.get(key) != value:
                raise SystemExit(f"resume manifest mismatch for {key}; use a new output directory")
        current.setdefault("theta", {name: spec[0] for name, spec in expected["parameters"].items()})
        current.setdefault("completed", [])
        current.setdefault("pending", None)
        return current
    result = dict(expected)
    result.update(theta={name: spec[0] for name, spec in expected["parameters"].items()}, completed=[], pending=None)
    atomic_json(path, result)
    return result


def make_perturbation(theta: dict[str, int], params: dict[str, tuple[int, int, int, int, float]],
                      seed: int, iteration: int, gamma: float = 0.101) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    rng = random.Random(seed + iteration * 1_000_003)
    plus: dict[str, int] = {}
    minus: dict[str, int] = {}
    signs: dict[str, int] = {}
    for name, (_, lo, hi, c0, _) in params.items():
        sign = rng.choice((-1, 1))
        c = max(1, round(c0 / ((iteration + 1) ** gamma)))
        signs[name] = sign
        plus[name] = max(lo, min(hi, theta[name] + c * sign))
        minus[name] = max(lo, min(hi, theta[name] - c * sign))
    return plus, minus, signs


def read_pairs(path: Path) -> tuple[int, float, int]:
    points = 0.0
    pairs = forfeits = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue  # interrupted trailing write; the runner will resume it
        gp = row.get("game_points")
        if not isinstance(gp, list) or len(gp) != 2:
            continue
        points += float(gp[0]) + float(gp[1])
        pairs += 1
        forfeits += len(row.get("forfeits") or [])
    return pairs, points, forfeits


def logit_elo(score: float) -> float:
    score = min(0.999, max(0.001, score))
    return 400.0 * math.log10(score / (1.0 - score))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--engine", required=True, type=Path)
    ap.add_argument("--net", required=True, type=Path)
    ap.add_argument("--openings", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--runner", type=Path, default=Path("tools/sprt.py"))
    budget = ap.add_mutually_exclusive_group()
    budget.add_argument("--nodes", type=int, default=10_000)
    budget.add_argument("--tc", help="real UCI clock, e.g. 3+0.03; use only for confirmation")
    ap.add_argument("--iterations", type=int, default=10)
    ap.add_argument("--pairs-per-iteration", type=int, default=16)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--hash-mb", type=int, default=128)
    ap.add_argument("--seed", type=int, default=2601216)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--claim-draw", action=argparse.BooleanOptionalAction, default=True,
                    help="claim claimable draws (default matches the campaign baseline)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    engine, net, openings, runner = (p.resolve() for p in (a.engine, a.net, a.openings, a.runner))
    for path in (engine, net, openings, runner):
        if not path.is_file():
            ap.error(f"file does not exist: {path}")
    if a.threads != 1:
        ap.error("SPSA screens are pinned to 1 engine thread; parallelism belongs to match concurrency")
    if a.pairs_per_iteration < 4 or a.iterations < 1 or a.concurrency < 1:
        ap.error("need >=4 pairs, >=1 iteration, and positive concurrency")
    if a.nodes is not None and a.nodes <= 0:
        ap.error("--nodes must be positive")

    params = DEFAULT_PARAMS
    if not a.dry_run:
        try:
            probe_uci(engine, params)
        except ValueError as exc:
            ap.error(str(exc))
    expected = {
        "schema": 1,
        "engine": str(engine), "engine_sha256": sha256(engine),
        "network": str(net), "network_sha256": sha256(net),
        "openings": str(openings), "openings_sha256": sha256(openings),
        "runner": str(runner), "runner_sha256": sha256(runner),
        "mode": {"nodes": a.nodes if a.tc is None else None, "tc": a.tc}, "claim_draw": a.claim_draw,
        "threads": a.threads, "hash_mb": a.hash_mb,
        "concurrency": a.concurrency, "pairs_per_iteration": a.pairs_per_iteration,
        "seed": a.seed, "parameters": {k: list(v) for k, v in params.items()},
        "method": "paired-spsa-screen-v1",
    }
    a.output.mkdir(parents=True, exist_ok=True)
    manifest_path = a.output / "manifest.json"
    manifest = load_manifest(manifest_path, expected)
    results_path = a.output / "iterations.jsonl"

    while len(manifest["completed"]) < a.iterations:
        iteration = len(manifest["completed"])
        pending = manifest.get("pending")
        if pending is None:
            plus, minus, signs = make_perturbation(manifest["theta"], params, a.seed, iteration)
            pending = {"iteration": iteration, "plus": plus, "minus": minus, "signs": signs}
            manifest["pending"] = pending
            atomic_json(manifest_path, manifest)
        elif pending.get("iteration") != iteration:
            raise SystemExit("pending iteration does not match completed prefix; refusing ambiguous resume")

        state = a.output / f"iter-{iteration + 1:03d}.state.jsonl"
        pgn = a.output / f"iter-{iteration + 1:03d}.pgn"
        log = a.output / f"iter-{iteration + 1:03d}.log"
        command = [sys.executable, str(runner), "--candidate", str(engine), "--baseline", str(engine), claim_draw_flag(a.claim_draw),
                   "--cand-opt", f"EvalFile={net}", "--base-opt", f"EvalFile={net}",
                   "--cand-opt", f"Hash={a.hash_mb}", "--base-opt", f"Hash={a.hash_mb}",
                   "--cand-opt", "Threads=1", "--base-opt", "Threads=1",
                   "--cand-opt", "Move Overhead=0", "--base-opt", "Move Overhead=0",
                   "--openings", str(openings), "--concurrency", str(a.concurrency),
                   "--max-pairs", str(a.pairs_per_iteration), "--min-pairs", str(a.pairs_per_iteration),
                   "--no-sprt-stop", "--state", str(state), "--pgn", str(pgn)]
        # Pin the non-tuned search switches explicitly. This prevents a future
        # engine-default change from silently changing the experiment.
        for option in PINNED_SEARCH_OPTIONS:
            command += ["--cand-opt", option, "--base-opt", option]
        if a.tc is None:
            command += ["--nodes", str(a.nodes)]
        else:
            command += ["--tc", a.tc]
        for name, value in pending["plus"].items():
            command += ["--cand-opt", f"{name}={value}"]
        for name, value in pending["minus"].items():
            command += ["--base-opt", f"{name}={value}"]

        if a.dry_run:
            print(json.dumps({"theta": manifest["theta"], "pending": pending,
                              "command": [str(x) for x in command]}, indent=2))
            return 0

        with log.open("a", encoding="utf-8") as out:
            out.write("\n$ " + subprocess.list2cmdline([str(x) for x in command]) + "\n")
            out.flush()
            rc = subprocess.call(command, cwd=runner.parent.parent, stdout=out, stderr=subprocess.STDOUT)
        if rc:
            raise SystemExit(f"SPRT runner exited {rc}; pending vector and state retained for resume")
        count, points, forfeits = read_pairs(state)
        if count != a.pairs_per_iteration:
            raise SystemExit(f"expected {a.pairs_per_iteration} complete pairs, found {count}; state retained")

        score = points / (2 * count)
        elo = logit_elo(score)
        # SPSA estimate for an integer-valued option vector. The update is
        # bounded to avoid a noisy short mini-match moving a parameter far.
        next_theta = dict(manifest["theta"])
        for name, (_, lo, hi, c0, a0) in params.items():
            spread = pending["plus"][name] - pending["minus"][name]
            if spread == 0:
                continue
            gradient = elo / spread
            ak = a0 / ((iteration + 5) ** 0.602)
            change = max(-5.0, min(5.0, ak * gradient))
            next_theta[name] = max(lo, min(hi, round(manifest["theta"][name] + change)))
        record = {**pending, "pairs": count, "candidate_score": score, "candidate_elo_estimate": elo,
                  "forfeits": forfeits, "theta_before": manifest["theta"], "theta_after": next_theta}
        with results_path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(record, sort_keys=True) + "\n")
        manifest["completed"].append(iteration)
        manifest["theta"] = next_theta
        manifest["pending"] = None
        atomic_json(manifest_path, manifest)
        print(f"iter={iteration + 1} score={score:.3f} mini-match-elo={elo:+.1f} forfeits={forfeits} theta={next_theta}", flush=True)

    print("SPSA screening complete; no promotion decision is implied. Confirm a frozen finalist with an independent SPRT.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

