#!/usr/bin/env python3
"""Queues Codex's existing A3 king-bucket candidate (branch codex/n7-king-bucket-mirror-compat-20261220 @3df5411f, worktree bt-codex-a3) as a Window-D run (cpu_fixed 2 units, ninja -j2, serial ctest, <=30 min, no benchmark)
AFTER the 90-minute Lichess window has been released (window90.log 'window released'), as agreed with the owner (Lichess window and training plans unchanged)."""
import subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); L = W / 'gen2-run/lichess/window90.log'
while not (L.exists() and 'window released' in L.read_text()): time.sleep(60)
for wt, tag in (('bt-codex-a3', 'a3-3df5411f'), ('bt-codex-tt', 'tt-prefetch'), ('bt-codex-see', 'see-reuse')):   # sequential, each <=30 min, cpu_fixed 2 units
    subprocess.run([str(W / 'pytorch-v05-cu132/Scripts/python.exe'), str(W / 'bt-nr/tools/codex_window_d.py'), str(W / wt), tag], cwd=str(W))
