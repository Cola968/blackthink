#!/bin/bash
# Save finished test logs durably on GitHub right after each test (claim_draw=False data only). $2 = N4 -> N4 series, else the N3 series.
if [ "$2" = N4 ]; then LD2=/home/user/nnue-data/search-n4-cd0; SUB=sprt-n4; else LD2=/home/user/nnue-data/search-n3-cd0; SUB=sprt-claimdraw-off; fi
R=/home/user/bt-n3-s5; T=$R/docs/test-logs/v0.5/$SUB
mkdir -p $T; cp $LD2/*.txt $T/ 2>/dev/null
cd $R && git add docs/test-logs/v0.5/$SUB && git commit -q -m "SPRT results ($SUB): $1" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" -m "Claude-Session: https://claude.ai/code/session_0114tTx2cMdDJCdEjhyCrMpF" 2>/dev/null
git push -q origin claude/search-n3-s5 2>&1 | tail -1
