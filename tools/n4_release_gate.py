#!/usr/bin/env python3
"""Independent, restartable Blackthink release-evidence runner; never deploys.

Use an immutable existing snapshot and a dedicated output directory. Take CPU
benchmarks only at an owner-controlled exclusive resource boundary. This tool
never stops production, changes the live bot, or starts a GPU trainer.
"""
import argparse
import copy
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, obj):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(cmd, log, cwd=None):
    start = time.monotonic()
    with Path(log).open("a", encoding="utf-8") as f:
        f.write("\n" + subprocess.list2cmdline([str(x) for x in cmd]) + "\n")
        f.flush()
        subprocess.run([str(x) for x in cmd], stdout=f, stderr=subprocess.STDOUT,
                       cwd=cwd, check=True)
    return time.monotonic() - start


def bind(root, spec):
    root.mkdir(parents=True, exist_ok=True)
    file = root / "inputs.json"
    if file.exists():
        if read(file) != spec:
            raise ValueError("input identity changed: use a new results directory")
    else:
        write(file, spec)


def normalized_manifest(m):
    result = copy.deepcopy(m)
    result["export"].pop("exporter_sha256")
    return result


def compare_manifests(base, fast):
    if normalized_manifest(base) != normalized_manifest(fast):
        raise ValueError("export parity failed: source, filters, splits or shard hashes differ")
    return sum(int(f["rows"]) for f in base["files"])


def export_gate(a, root):
    base = a.baseline_dataset.resolve()
    source = a.source.resolve()
    exporter = a.exporter.resolve()
    reference = read(base / "manifest.json")
    opts = reference["export"]
    if len(reference["games"]) != a.expected_games:
        raise ValueError("baseline snapshot game count does not equal requested count")
    if len(list((source / "games").glob("*.json"))) != a.expected_games:
        raise ValueError("source is not the exact immutable snapshot")
    exclusion = a.exclude_openings.resolve() if a.exclude_openings else None
    if opts["opening_exclusion_sha256"] != (sha(exclusion) if exclusion else None):
        raise ValueError("opening exclusion mismatch")
    if root.is_relative_to(base) or root.is_relative_to(source):
        raise ValueError("must place results outside source and baseline dataset")
    identity = {"mode": "export", "baseline_manifest": sha(base / "manifest.json"),
                "exporter": sha(exporter), "source": str(source),
                "source_config": sha(source / "config.json"), "games": a.expected_games,
                "exclusion": sha(exclusion) if exclusion else None, "workers": a.workers}
    bind(root, identity)
    out = root / "fast-dataset"
    log = root / "export.log"
    if not out.exists():
        cmd = [sys.executable, exporter, "export", "--source", source, "--out", out,
               "--seed", opts["seed"], "--validation-percent", opts["validation_percent"],
               "--shards", opts["shards"], "--max-cp", opts["max_cp"], "--workers", a.workers]
        if opts["include_unfinished"]:
            cmd.append("--include-unfinished")
        if exclusion:
            cmd.extend(["--exclude-openings", exclusion])
        elapsed = run(cmd, log)
        write(root / "export-timing.json", {"seconds": elapsed, "isolated": False})
    fast = read(out / "manifest.json")
    if fast["export"]["exporter_sha256"] != identity["exporter"]:
        raise ValueError("candidate exporter provenance mismatch")
    rows = compare_manifests(reference, fast)
    # Both actual datasets are checked, not just their manifest claims.
    run([sys.executable, exporter, "verify", "--dataset", base], log)
    run([sys.executable, exporter, "verify", "--dataset", out], log)
    if sha(base / "manifest.json") != identity["baseline_manifest"]:
        raise ValueError("baseline changed during verification")
    # Recheck source bytes even if a candidate export was reused on restart.
    for game in reference["games"]:
        if sha(source / "games" / f"{game['index']:09d}.json") != game["sha256"]:
            raise ValueError(f"source game changed: {game['index']}")
    return {"gate": "PASS", "games": a.expected_games, "rows": rows,
            "exact_shard_and_filter_parity": True,
            "candidate_manifest_sha256": sha(out / "manifest.json"),
            "note": "Export parity only; pack, D1-D6 and N3 sanity remain mandatory."}


def worker_gate(a, root):
    if not a.exclusive_cpu:
        raise ValueError("requires isolated CPU boundary; no production/QC/matches in parallel")
    bench = load_module("scaling", a.benchmark_script)
    executables = {"baseline": a.baseline.resolve(), "v5": a.candidate.resolve()}
    net = a.net.resolve()
    fixture = a.openings.resolve()
    raw = [x.split(maxsplit=1)[1] for x in fixture.read_text().splitlines() if x.strip()]
    if len(set(raw)) < 64 or a.repeat < 1 or a.runs < 3:
        raise ValueError("requires at least 64 distinct opening lines and 3 repetitions")
    jobs = [f"{i} {op}\n" for i, op in enumerate(raw * a.repeat)]
    opts = ["--eval-file", str(net), "--nodes", "4000", "--fast-nodes", "400",
            "--hash", "16", "--random-plies", "8", "--max-plies", "300", "--sample-every", "3"]
    bind(root, {"mode": "workers", "binaries": {k: sha(v) for k,v in executables.items()},
                "network": sha(net), "fixture": sha(fixture), "benchmark": sha(a.benchmark_script),
                "options": opts, "repeat": a.repeat, "runs": a.runs})
    arms = [(name, w) for name in executables for w in (8,12,16)]
    records = []
    # Rerun whole timing batch after interruption to prevent mixed-load medians.
    for r in range(a.runs):
        order = arms if r % 2 == 0 else list(reversed(arms))
        for name, workers in order:
            m = bench.measure(str(executables[name]), opts, jobs, workers)
            records.append(dict(m, arm=name, workers=workers, run=r))
            write(root / "partial-timings.json", records)
            print(name, workers, round(m["games_per_min"], 2), flush=True)
    if len({r["digest"] for r in records}) != 1:
        raise ValueError("cross-engine/worker deterministic parity failed")
    medians = {f"{name}-{w}": statistics.median(
        r["games_per_min"] for r in records if r["arm"] == name and r["workers"] == w)
        for name,w in arms}
    best = max((w for w in (8,12,16)), key=lambda w: medians[f"v5-{w}"])
    ratio = medians[f"v5-{best}"] / medians["baseline-8"]
    return {"gate": "PASS" if ratio > 1.0 else "NO_GAIN", "exact_parity": True,
            "median_games_per_min": medians, "best_candidate_workers": best,
            "candidate_vs_current_8_ratio": ratio, "runs": records,
            "note": "Raw native game throughput, not unique QC-passing positions/hour; no automatic switch."}


def strength_gate(a, root):
    if not a.exclusive_cpu:
        raise ValueError("time SPRTs require isolated CPU resources")
    import chess
    def positions(path):
        result = set()
        for line in path.read_text().splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            b = chess.Board()
            for move in line.split():
                b.push_uci(move)
            result.add(" ".join(b.fen().split()[:4]))
        return result
    if len(positions(a.openings)) < 64 or len(positions(a.confirm_openings)) < 64:
        raise ValueError("at least 64 distinct opening positions in each set")
    if positions(a.openings) & positions(a.confirm_openings):
        raise ValueError("screen and confirm opening positions overlap")
    if a.max_pairs < 400:
        raise ValueError("formal strength gate requires at least 400 available pairs")
    files = ("baseline", "candidate", "net", "openings", "confirm_openings", "sprt_script")
    bind(root, {"mode":"strength", "hashes": {k:sha(getattr(a,k)) for k in files},
                "max_pairs":a.max_pairs, "elo0":0, "elo1":20, "alpha":0.05, "beta":0.05,
                "time_controls":["3+0.03","10+0.1"],"threads":1,"hash_mb":128})
    sprt = load_module("release_sprt", a.sprt_script)
    results = {}
    for stem, tc, openings in (("screen", "3+0.03", a.openings),
                               ("confirm", "10+0.1", a.confirm_openings)):
        state,pgn,log = [root / (stem + x) for x in (".jsonl",".pgn",".log")]
        cmd = [sys.executable,a.sprt_script,"--candidate",a.candidate,"--baseline",a.baseline,
               "--openings",openings,"--concurrency",1,"--max-pairs",a.max_pairs,
               "--elo0",0,"--elo1",20,"--alpha",0.05,"--beta",0.05,"--min-pairs",30,
               "--state",state,"--pgn",pgn,"--tc",tc]
        for side in ("cand","base"):
            for opt in (f"EvalFile={a.net.resolve()}","Threads=1","Hash=128"):
                cmd.extend([f"--{side}-opt",opt])
        run(cmd,log)
        recs,dropped = sprt.load_state(str(state))
        verdict, used, llr, contiguous = sprt.ordered_decision(
            {i:r["penta"] for i,r in recs.items()},0,20,0.05,0.05,30)
        forfeits = {side:sum(r["forfeits"].count(side) for i,r in recs.items() if i < used)
                    for side in ("candidate","baseline")}
        results[stem] = {"verdict":verdict,"pairs_used":used,"llr":llr,
                         "contiguous_pairs":contiguous,"dropped":dropped,"forfeits":forfeits,
                         "state_sha256":sha(state),"pgn_sha256":sha(pgn)}
        write(root / "strength-progress.json",results)
        if verdict != "H1 accepted (PASS)":
            return {"gate":"NOT_CONFIRMED","tests":results}
    return {"gate":"PASS","tests":results,
            "note":"Relative time-control strength only; no absolute Elo or live deployment inferred."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    e = sub.add_parser("export")
    for x in ("baseline-dataset","source","exporter","out"):
        e.add_argument("--"+x, required=True,type=Path)
    e.add_argument("--expected-games",required=True,type=int)
    e.add_argument("--exclude-openings",type=Path)
    e.add_argument("--workers",type=int,default=2)
    w = sub.add_parser("workers")
    for x in ("baseline","candidate","net","openings","benchmark-script","out"):
        w.add_argument("--"+x, required=True,type=Path)
    w.add_argument("--exclusive-cpu",action="store_true")
    w.add_argument("--repeat",type=int,default=4)
    w.add_argument("--runs",type=int,default=3)
    st = sub.add_parser("strength")
    for x in ("baseline","candidate","net","openings","confirm-openings","sprt-script","out"):
        st.add_argument("--"+x,required=True,type=Path)
    st.add_argument("--max-pairs",type=int,default=400)
    st.add_argument("--exclusive-cpu",action="store_true")
    a = p.parse_args()
    root = a.out.resolve()
    if a.mode == "export" and (a.workers < 1 or a.expected_games < 1):
        p.error("positive games and worker counts required")
    if a.mode == "export" and any(root.is_relative_to(x.resolve()) for x in (a.source,a.baseline_dataset)):
        p.error("output must be outside source and baseline")
    root.mkdir(parents=True,exist_ok=True)
    with exclusive_lock(root / ".gate-running"):
        # Withdraw stale PASS first; interrupted revalidation is not a PASS.
        report = root / "result.json"
        write(report, {"gate":"RUNNING"})
        try:
            result = {"export":export_gate,"workers":worker_gate,"strength":strength_gate}[a.mode](a,root)
        except Exception as exc:
            write(report, {"gate":"FAIL","error":str(exc)})
            raise
        write(report,result)
        print(json.dumps({k:v for k,v in result.items() if k != "runs"},indent=2))


@contextmanager
def exclusive_lock(path):
    # Persistent lock file; kernel releases the lock on process death.
    with Path(path).open("a+b") as f:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                yield
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


if __name__ == "__main__":
    main()
