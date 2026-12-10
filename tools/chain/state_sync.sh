#!/bin/bash
# Called by tools/sprt.py every N pairs: $1 = <state>.ckpt.json, $2 = <state>.jsonl. One sync at a time (flock); never pushes an older
# checkpoint over a newer one (compares pair counts against the branch head after a fetch); never force-pushes; failures never affect the test.
exec 9>/home/user/state_sync.lock; flock -n 9 || exit 0
W=/home/user/bt-state; cd $W || exit 0
git fetch -q origin claude/n4-state 2>/dev/null && git reset -q --hard FETCH_HEAD 2>/dev/null
b=$(basename "$2" .jsonl)
new=$(python3 -c "import json;print(json.load(open('$1'))['pairs'])" 2>/dev/null) || exit 0
old=$(python3 -c "import json;print(json.load(open('n4/$b.ckpt.json'))['pairs'])" 2>/dev/null || echo -1)
[ "$new" -gt "$old" ] || exit 0
cp "$1" n4/$b.ckpt.json; cp "$2" n4/$b.jsonl; [ -f "$2.cfg.json" ] && cp "$2.cfg.json" n4/$b.cfg.json
( cd n4 && sha256sum $b.jsonl $b.ckpt.json > $b.sha256 )
git add n4 && git commit -q -m "checkpoint $b $new pairs

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_0114tTx2cMdDJCdEjhyCrMpF" 2>/dev/null
git push -q origin claude/n4-state 2>/dev/null
exit 0
