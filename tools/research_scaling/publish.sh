#!/bin/bash
# Copy the small result files (no data, no weights) into docs and push them.  usage: publish.sh WORKDIR MESSAGE
W=$1; T=$(cd "$(dirname "$0")/.." && pwd); D=$T/../docs/research/scaling-20261223; mkdir -p $D/logs
cp $W/w/summary-*.json $W/w/timing.jsonl $D/ 2>/dev/null
for f in $W/w/packs/*/audit.json; do [ -f $f ] && cp $f $D/logs/audit-$(basename $(dirname $f)).json; done
for f in $W/w/packs/*/manifest.json; do [ -f $f ] && cp $f $D/logs/manifest-$(basename $(dirname $f)).json; done
for f in $W/w/runs/*.log; do [ -f $f ] && grep -E 'val_loss|finished' $f | tail -3 > $D/logs/train-$(basename $f); done
for f in $W/w/match/*.log; do [ -f $f ] && grep '^final:' $f | sed "s/^/$(basename $f .log) /"; done > $D/matches.txt
cp $W/night.log $W/gen.log $D/logs/ 2>/dev/null
git -C $T/.. add docs/research/scaling-20261223 && git -C $T/.. commit -qm "Scaling study: $2 [skip ci]

Co-Authored-By: Claude Sonnet 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_0114tTx4L6P8apQKdDHAtvrY" && git -C $T/.. push -q || true
