#!/usr/bin/env python3
"""Bounded, local Blackthink experiment queue; never modifies Git or releases."""
import argparse
import hashlib
import json
import math
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

FINAL = re.compile(
    r"^final: pairs\s+(\d+) games\s+(\d+)\s+W/D/L\s+(\d+)/(\d+)/(\d+)"
    r"\s+penta \[([^\]]+)\]\s+Elo ([+-]?\d+\.\d+) \[((?:[+-]?\d+\.\d+|[+-]?nan)), ((?:[+-]?\d+\.\d+|[+-]?nan))\]"
    r"\s+LLR ([+-]?\d+\.\d+) \(([+-]?\d+\.\d+), ([+-]?\d+\.\d+)\)"
    r"\s+forfeits c/b (\d+)/(\d+)\s*$", re.M)
VERDICT = re.compile(r"^verdict: (.*?)\s+wall time", re.M)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def opening_lines(path):
    lines = [" ".join(s.split()) for s in path.read_text(encoding="utf-8").splitlines()
             if s.strip() and not s.lstrip().startswith("#")]
    if len(set(lines)) != len(lines):
        raise ValueError(f"Duplicate openings in {path}")
    return lines


def parse_match(text, planned_pairs):
    m, v = FINAL.findall(text), VERDICT.findall(text)
    if len(m) != 1 or len(v) != 1:
        raise ValueError("Missing or ambiguous final match report")
    a = m[0]
    pairs, games, w, d, l = map(int, a[:5])
    penta = [int(x.strip()) for x in a[5].split(",")]
    if (pairs != planned_pairs or games != pairs * 2 or games != w+d+l
            or len(penta) != 5 or any(x < 0 for x in penta) or sum(penta) != pairs
            or sum(i*x for i,x in enumerate(penta)) != 2*w+d):
        raise ValueError("Incomplete or inconsistent paired match")
    elo, lo, hi, llr, lower, upper = map(float, a[6:12])
    if pairs == 1 and math.isnan(lo) and math.isnan(hi):
        lo = hi = None
    elif not (math.isfinite(lo) and math.isfinite(hi) and lo <= elo <= hi):
        raise ValueError("Invalid confidence interval")
    fc, fb = map(int, a[12:14])
    return dict(pairs=pairs, games=games, wdl=[w,d,l], elo=elo, lower=lo,
                upper=hi, llr=llr, llr_lower=lower, llr_upper=upper,
                forfeits=[fc,fb], verdict=v[0])


def gate(result):
    """Conservative experimental selection, not a release decision."""
    return (result["verdict"] == "H1 accepted (PASS)"
            and result["llr"] >= result["llr_upper"] >= 2.94
            and result["lower"] is not None and result["lower"] > 0 and result["elo"] > 0
            and result["forfeits"] == [0,0])


def tc_seconds(tc):
    parts = tc.split("+")
    if len(parts) != 2:
        raise ValueError("Time control must be base+increment")
    base, inc = map(float, parts)
    if not all(math.isfinite(x) for x in (base,inc)) or base <= 0 or inc < 0:
        raise ValueError("Invalid time control")
    return base, inc


def local_path(base, value):
    p = Path(value)
    return (base / p).resolve() if not p.is_absolute() else p.resolve()


def validate(plan, base, smoke):
    if not isinstance(plan, dict):
        raise ValueError("Expected JSON object")
    if not local_path(base, plan["baseline"]).is_file():
        raise ValueError("Baseline binary missing")
    candidates = plan["candidates"]
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= 8:
        raise ValueError("Queue must contain 1–8 explicitly approved candidates")
    seen = set()
    for c in candidates:
        name = c["id"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", name) or name in seen:
            raise ValueError("Unsafe or duplicate candidate id")
        seen.add(name)
        if c["kind"] not in ("search", "nnue") or not c.get("hypothesis"):
            raise ValueError("Candidate needs kind and hypothesis")
        if bool(c.get("binary")) == bool(c.get("prepare")):
            raise ValueError("Provide either existing binary or preparation commands")
        for key in ("prepare", "tests", "sanitizers"):
            for argv in c.get(key, []):
                if not isinstance(argv,list) or not argv or not all(isinstance(x,str) and x for x in argv):
                    raise ValueError("Commands must be argument arrays")
        if not smoke and (not c.get("tests") or not c.get("sanitizers")):
            raise ValueError("Real experiments require explicit correctness and sanitizer commands")
        if c.get("binary") and not local_path(base,c["binary"]).is_file():
            raise ValueError("Candidate binary missing")
        if not smoke and not c.get("provenance"):
            raise ValueError("Record source revision, compiler/flags or network/data provenance")
    lists = []
    for key in ("screen", "confirm"):
        phase = plan[key]
        pairs = phase["pairs"]
        if type(pairs) is not int or not ((1 <= pairs <= 4) if smoke else (100 <= pairs <= 2000)):
            raise ValueError("Smoke needs 1–4 pairs; real stages need 100–2000 pairs")
        tc_seconds(phase["tc"])
        lines = opening_lines(local_path(base, phase["openings"]))
        if len(lines) < pairs:
            raise ValueError("Not enough distinct openings for fixed-size match")
        lists.append(set(lines[:pairs]))
    if lists[0] & lists[1]:
        raise ValueError("Screen and confirmation require disjoint opening move sequences")
    first, second = tc_seconds(plan["screen"]["tc"]), tc_seconds(plan["confirm"]["tc"])
    if not smoke and (second[0] < first[0] or second[1] < first[1] or second == first):
        raise ValueError("Confirmation time control must be longer")
    return candidates


def write_json(path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8")
    tmp.replace(path)


def run_command(argv, cwd, log):
    with log.open("w", encoding="utf-8") as f:
        f.write("Command: " + json.dumps(argv) + "\n")
        f.flush()
        result = subprocess.run(argv, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, check=False)
    if result.returncode:
        raise RuntimeError(f"Exit {result.returncode}: {log.name}")


def frozen_copy(src, dst):
    shutil.copy2(src, dst)
    if digest(src) != digest(dst):
        raise RuntimeError("Binary changed while being copied")
    return dst


def execute(plan, base, out, smoke, runner):
    candidates = validate(plan, base, smoke)
    out.mkdir(parents=True, exist_ok=False)
    write_json(out/"plan.json", plan)
    def emit(event, **fields):
        row = dict(time=datetime.now(timezone.utc).isoformat(), event=event, **fields)
        with (out/"events.jsonl").open("a",encoding="utf-8") as f:
            f.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")
        print(json.dumps(row, ensure_ascii=False), flush=True)

    original = local_path(base, plan["baseline"])
    champion = frozen_copy(original, out/("baseline"+original.suffix))
    champion_hash = digest(champion)
    runner = frozen_copy(runner, out/"match-runner.py")
    runner_hash = digest(runner)
    # Freeze the exact opening suites before any candidate command executes.
    suites = {}
    for key in ("screen","confirm"):
        src = local_path(base,plan[key]["openings"])
        dst = out/(key+"-openings.txt")
        dst.write_text("\n".join(opening_lines(src)[:plan[key]["pairs"]])+"\n",encoding="utf-8")
        suites[key] = (dst,digest(dst))
    emit("start", smoke=smoke, champion_sha256=champion_hash,
         suites={k:v[1] for k,v in suites.items()}, runner_sha256=runner_hash,
         platform=platform.platform(), processor=platform.processor(), python=platform.python_version(), concurrency=1)
    results = []
    for c in candidates:
        name = c["id"]
        folder = out/name
        folder.mkdir()
        built = folder/("built.exe" if sys.platform=="win32" else "built")
        candidate = folder/("candidate.exe" if sys.platform=="win32" else "candidate")
        current = dict(id=name, kind=c["kind"], hypothesis=c["hypothesis"],
                       provenance=c.get("provenance"), baseline_sha256=champion_hash)
        emit("candidate_started", **current)
        try:
            values = {"candidate_dir":str(folder), "candidate":str(built),
                      "champion":str(champion), "python":sys.executable}
            def expand(argv):
                for key,val in values.items():
                    argv = [s.replace("{"+key+"}",val) for s in argv]
                return argv
            for i, cmd in enumerate(c.get("prepare", [])):
                run_command(expand(cmd), folder, folder/f"prepare-{i+1}.log")
            src = local_path(base,c["binary"]) if c.get("binary") else built
            frozen_copy(src,candidate)
            chash = digest(candidate)
            current["candidate_sha256"] = chash
            values["candidate"] = str(candidate)
            for i, cmd in enumerate(c.get("tests", [])):
                run_command(expand(cmd), folder, folder/f"test-{i+1}.log")
            for i, cmd in enumerate(c.get("sanitizers", [])):
                run_command(expand(cmd), folder, folder/f"sanitizer-{i+1}.log")
            if digest(candidate)!=chash or digest(champion)!=champion_hash:
                raise RuntimeError("Frozen binary modified")
            if chash == champion_hash and not smoke:
                raise RuntimeError("Identical binary is not a new candidate")
            accepted = True
            for key in ("screen","confirm"):
                phase = plan[key]
                openings, ohash = suites[key]
                if digest(openings)!=ohash or digest(runner)!=runner_hash:
                    raise RuntimeError("Frozen openings or runner modified")
                cmd = [sys.executable,str(runner),"--candidate",str(candidate),"--baseline",str(champion),
                       "--openings",str(openings),"--tc",phase["tc"],"--max-pairs",str(phase["pairs"]),
                       "--concurrency","1","--elo0","0","--elo1","20","--no-sprt-stop",
                       "--pgn",str(folder/(key+".pgn"))]
                # These options are supported by both Blackthink V0.3 builds.
                for opt in plan.get("options", ["Hash=16"]):
                    cmd += ["--cand-opt",opt,"--base-opt",opt]
                log = folder/(key+".log")
                run_command(cmd, folder, log)
                result = parse_match(log.read_text(encoding="utf-8"),phase["pairs"])
                passed = gate(result)
                reported = {**result, "measurement": "relative_to_experimental_baseline"}
                if smoke:
                    reported.update(elo=None, lower=None, upper=None, measurement="smoke_not_rating")
                current[key] = reported
                emit("match_complete",id=name,phase=key,smoke=smoke,**reported)
                if digest(candidate)!=chash or digest(champion)!=champion_hash or digest(openings)!=ohash or digest(runner)!=runner_hash:
                    raise RuntimeError("Frozen match inputs modified")
                if not passed:
                    accepted = False
                    if not smoke:
                        break
            if smoke:
                current["status"]="smoke_only"
            elif accepted:
                current["status"]="experimental_champion"
                champion,champion_hash=candidate,chash
            else:
                current["status"]="not_selected"
        except Exception as exc:
            current.update(status="error",reason=str(exc))
            if not champion.is_file() or digest(champion)!=champion_hash:
                current["reason"] += "; champion integrity violation, queue aborted"
                results.append(current)
                write_json(out/"results.json",results)
                emit("fatal",**current)
                raise RuntimeError(current["reason"]) from exc
        results.append(current)
        write_json(out/"results.json",results)
        emit("candidate_complete",**current)
    write_json(out/"champion.json",dict(path=str(champion),sha256=champion_hash,
                                      experimental=True,release_approved=False,smoke=smoke))
    emit("complete", champion_sha256=champion_hash, release_approved=False)
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--execute",action="store_true",help="execute only a locally reviewed, trusted plan")
    p.add_argument("--smoke",action="store_true",help="tiny integration test; never selects a candidate")
    a=p.parse_args()
    plan=json.loads(a.plan.read_text(encoding="utf-8"))
    base=a.plan.resolve().parent
    validate(plan,base,a.smoke)
    if not a.execute:
        print("Plan valid. Dry run: no commands, GPU jobs or matches were started.")
        return
    results=execute(plan,base,a.out.resolve(),a.smoke,Path(__file__).resolve().with_name("sprt.py"))
    if any(x["status"]=="error" for x in results):
        raise SystemExit(1)


if __name__=="__main__":
    main()
