#!/bin/bash
# copies results, state, SPSA, night data and checkpoints (new or grown files only) to D:, never deletes; prints a short night status
cd "$(dirname "$0")" || exit 1; B=/d/Blackthink-Sicherung-20261228; mkdir -p $B
cp -ru results.jsonl MARATHON_STATE.md supervisor.log spsa cfg logs study matches data night $B/ && mkdir -p $B/engines $B/train/a4s8 && cp -u engines/*.bnn $B/engines/ && cp -ru engines/n7 $B/engines/ && cp -u train/a4s8/ema-07.pt $B/train/a4s8/ ; for n in a4-night ft2 ft2long g3; do [ -d train/$n ] && mkdir -p $B/train/$n && cp -u train/$n/ema-*.pt $B/train/$n/; done
[ -d final ] && cp -ru final $B/
date; du -sh $B | cut -f1; grep -E "START|END|DONE|ERROR|policy|SUSPEND" supervisor.log | tail -n 5 | cut -c1-170; grep STATUS supervisor.log | tail -n 1 | cut -c1-230
for f in $(ls -t logs/90*.log 2>/dev/null | head -1); do tail -n 1 $f; done; tail -n 3 /c/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/bt-nr/thermal*.log 2>/dev/null | tail -2
