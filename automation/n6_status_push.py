#!/usr/bin/env python3
"""Every 15 min: write docs/V0.5/N6-CAMPAIGN-STATUS.md and push branch claude/n51-night.
Read-only on campaign data. Push failures are logged (stdout+stderr, exit code); a rejected push is
retried once after `git pull --rebase` (never force). Progress text comes from n6pilot/progress.md."""
import json, shutil, subprocess, sys, time
from pathlib import Path
W = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work")
R = W / "bt-n51"; O = W / "n51-night-2026-12-12" / "n6pilot"
ACC = W / "blackthink-publish" / "_n6-acceptance"
DOC = R / "docs" / "V0.5" / "N6-CAMPAIGN-STATUS.md"
BR = "claude/n51-night"

def log(*a): print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)
def run(c, **k): return subprocess.run(c, capture_output=True, text=True, cwd=R, **k)
def rd(p, n=60):
    try: return "\n".join(Path(p).read_text(errors="replace").splitlines()[:n])
    except OSError: return "(missing)"

def procs():
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
        "(Get-CimInstance Win32_Processor).LoadPercentage; Get-Process fastchess,stockfish,bt_selfplay,blackthink*,candidate* -ErrorAction SilentlyContinue | % { $_.Name+'#'+$_.Id }"],
        capture_output=True, text=True).stdout.split()
    return (r[0] if r else "?"), r[1:]

def runners():
    """actual python runners (script names) + log/result freshness of the diagnosis"""
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
        "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | % { $_.ProcessId.ToString()+' '+$_.CommandLine }"],
        capture_output=True, text=True).stdout.splitlines()
    keys = ("n6_miss_diagnosis", "n6_quality_gate", "sprt.py", "n6_datagen_bench", "n6_status_push", "lichess_gate")
    return [l[:140] for l in r if any(k in l for k in keys)]

def diag():
    D = O / "diag"; out = []
    try:
        meta = json.loads((D / "meta.json").read_text()); total = len(meta["positions"])
        pj = D / "positions.jsonl"; n = len(pj.read_text().splitlines()) if pj.exists() else 0
        out.append(f"- diagnosis: {n}/{total} positions analysed")
        for f in (pj, D / "run.log"):
            if f.exists(): out.append(f"- {f.name}: last write {time.strftime('%H:%M:%S', time.localtime(f.stat().st_mtime))}")
        out.append("- last log line: " + rd(D / "run.log", 400).splitlines()[-1][:160])
    except Exception as e: out.append(f"- diagnosis: n/a ({e!r})")
    return "\n".join(out)

def newest():
    try:
        fs = sorted([p for p in ACC.rglob("*") if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)[:4]
        return "\n".join(f"  - {p.relative_to(ACC)} ({time.strftime('%m-%d %H:%M', time.localtime(p.stat().st_mtime))})" for p in fs)
    except OSError: return "  (n/a)"

def push():
    for attempt in (1, 2):
        r = run(["git", "push", "origin", BR])
        if r.returncode == 0:
            log("push ok", r.stderr.strip().splitlines()[-1:] ); return True
        log(f"PUSH FAILED attempt {attempt} rc={r.returncode}", (r.stdout + r.stderr).strip()[-600:])
        if attempt == 1:
            p = run(["git", "pull", "--rebase", "origin", BR])
            log("pull --rebase rc", p.returncode, (p.stdout + p.stderr).strip()[-400:])
            if p.returncode != 0:
                run(["git", "rebase", "--abort"]); log("rebase aborted - manual action needed"); return False
    return False

def once():
    free = shutil.disk_usage("C:\\").free / 2**30
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,temperature.gpu", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    load, plist = procs()
    body = ["# N6 status (auto, 15 min)", "", time.strftime("Updated %Y-%m-%d %H:%M:%S local"), "",
            f"- CPU load now: {load} %; test/engine processes: {', '.join(plist) or 'none'}",
            f"- free disk C: {free:.1f} GiB; GPU util/mem/temp: {gpu}",
            "- python runners:", *[f"  - {x}" for x in runners()], diag(), "",
            "- newest Codex acceptance files:", newest(), "",
            "## Progress (maintained by Claude)", rd(O / "progress.md"), "",
            "No release, deployment, merge or strength claim beyond documented SPRTs. Lichess bot stays paused until N6-ACCEPTANCE.json is fully passing.", ""]
    DOC.write_text("\n".join(body), encoding="utf-8")
    run(["git", "add", str(DOC)])
    msg = "N6 status\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_0114tTx2JU6CRNBsoruZ41dc"
    c = run(["git", "commit", "-m", msg, "--", str(DOC)])
    log("commit rc", c.returncode)
    push()

if __name__ == "__main__":
    while True:
        try: once()
        except Exception as e: log("status error", repr(e))
        time.sleep(900)
