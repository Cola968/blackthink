# Completed fail-high retention and real-game case probes
Fail-high retention: 504 unique 25k-node comparisons complete (378 + 126 resumed after a worker setup/network-load timeout). Linux candidate search.cpp compiled -O1; base -O3, fixed nodes only, not a time comparison. Binary SHA256 bb229511fd2521777601734097bd1c6c01511294eaa3e90e131693faff7c971b. One changed bestmove (286); fresh SF11 500k ref/base/candidate +163/+133/+117. No gross rescue, no release.

## Independent real-game replay
500-163 ply 78: SF reference +172cp, originally played e5e4 -604cp. RC at 500k chooses h8g7 (SF +86cp), not reference h4a4, but avoids a gross miss (86cp measured loss). RC forced search e5e4 -566, h4a4 +71.
500-268 ply 58: reference h6h5 -271cp, originally b3a2 mate -5. Root trace at 100k: h6h5 depth8 index25 r2 score +299 versus alpha +303, only 85 nodes; at depth9 final attempt index32 r3, spent 26,851 nodes before stop. The stop score is invalid and must not be interpreted as an estimate; total root candidate nodes 27,463. RC at 500k selects b4d3 (RC -235cp, SF -781cp), 510cp worse than reference. Forced h6h5 RC -300, and original b3a2 RC mate -5. A changed move is not necessarily a rescued blunder. Here both late root coverage and an optimistic searched alternative are implicated; a static NNUE-only cause is not proven. The original mate blunder does disappear with more nodes, but another gross choice remains.
500-363 ply94: at 100k the RC finds the reference g6g5 and searches it first at depth12. No general claim about arbitrary deeper searches.

## Next experiment
Completed-iteration root history stores near-alpha reduced quiet candidate observations separately from in-progress aspiration passes and reuses the data only for next-iteration ordering. 60cp gap, bounded ordering bonus; no extra node budget. Patch, build and initial tests are separate from main. Do not promote until development comparisons, independent holdout and real time-control validation support it.
