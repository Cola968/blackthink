#!/usr/bin/env python3
"""Every 15 min: write docs/V0.5/N6-CAMPAIGN-STATUS.md (compact) and push branch claude/n51-night. Read-only on campaign data."""
import json, shutil, subprocess, sys, time
from pathlib import Path
W = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work")
R = W / "bt-n51"; O = W / "n51-night-2026-12-12" / "n6pilot"
DOC = R / "docs" / "V0.5" / "N6-CAMPAIGN-STATUS.md"

def tail(p, n):
    try: return "\n".join(Path(p).read_text(errors="replace").splitlines()[-n:])
    except OSError: return "(missing)"

def run(c, **k): return subprocess.run(c, capture_output=True, text=True, **k)

def once():
    free = shutil.disk_usage("C:\\").free / 2**30
    gpu = run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,temperature.gpu", "--format=csv,noheader"]).stdout.strip()
    att = sorted(O.glob("pilot5.attempt*.out"))
    camp = O / "campaign" / "campaign.json"
    body = ["# N6 campaign status (auto, read-only monitor)", "", time.strftime("Updated %Y-%m-%d %H:%M:%S local"), "",
            f"- free disk C: {free:.1f} GiB", f"- GPU util/mem/temp: {gpu}", f"- campaign.json present: {camp.exists()}", "",
            "## chain.log (last 12)", "```", tail(O / "chain.log", 12)[-2500:], "```", "",
            "## pilot5 output (last 8)", "```", (tail(att[-1], 8)[-2000:] if att else "(not started)"), "```", "",
            "No release, deployment, merge or strength claim. Teacher C_R2 is unproven in strength (SPRT vs WDL15 inconclusive).", ""]
    DOC.write_text("\n".join(body), encoding="utf-8")
    run(["git", "add", str(DOC)], cwd=R)
    msg = "N6 campaign status\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_0114tTx2JU6CRNBsoruZ41dc"
    run(["git", "commit", "-m", msg, "--", str(DOC)], cwd=R)
    run(["git", "push", "origin", "claude/n51-night"], cwd=R)

while True:
    try: once()
    except Exception as e: print("status error", e, flush=True)
    time.sleep(900)
