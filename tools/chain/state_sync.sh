#!/bin/bash
# Called by tools/sprt.py every N pairs: $1 = <state>.ckpt.json, $2 = <state>.jsonl. Copies both (plus cfg/ckpt sidecars)
# to the state branch worktree and pushes. One sync at a time (flock); failures never affect the running test.
exec 9>/home/user/state_sync.lock; flock -n 9 || exit 0
W=/home/user/bt-state; cd $W || exit 0
b=$(basename "$2" .jsonl)
cp "$1" n4/$b.ckpt.json; cp "$2" n4/$b.jsonl; [ -f "$2.cfg.json" ] && cp "$2.cfg.json" n4/$b.cfg.json
git add n4 && git commit -q -m "checkpoint $b $(python3 -c "import json;print(json.load(open('$1'))['pairs'])" 2>/dev/null) pairs

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_0114tTx2cMdDJCdEjhyCrMpF" 2>/dev/null
git push -q origin claude/n4-state 2>/dev/null || { git push -q origin claude/n4-state 2>/dev/null; }
exit 0
