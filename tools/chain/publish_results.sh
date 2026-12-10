#!/bin/bash
# Save finished test logs durably on GitHub right after each test (claim_draw=False data only, separate from the old claim_draw=True data).
LD2=/home/user/nnue-data/search-n3-cd0; R=/home/user/bt-n3-s5; T=$R/docs/test-logs/v0.5/sprt-claimdraw-off
mkdir -p $T; cp $LD2/*.txt $T/ 2>/dev/null; cp $LD2/*.pgn.gz $T/ 2>/dev/null
cd $R && git add docs/test-logs/v0.5/sprt-claimdraw-off && git commit -q -m "SPRT results (claim_draw off, speed build, N3): $1" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" -m "Claude-Session: https://claude.ai/code/session_0114tTx2cMdDJCdEjhyCrMpF" 2>/dev/null
git push -q origin claude/search-n3-s5 2>&1 | tail -1
