# A11W: move signatures, 20 December 2026

Source: sibling phase1-final and phase2-final PGNs (night calibration 7ccd17c). All games, including forfeits. For each main line discard the result and move numbers, assign SAN by White header and alternating plies. Skip first eight plies for move counts. B = Blackthink, O = opponent. Checks count trailing + only, not mate. Promotions count =, long castles O-O-O. Long = at least 159 plies. Promo games include either side promoting. Last six fields are games and Blackthink points for each overlapping subset. No engine evaluations. Length and promotions are outcomes, not starting conditions; neither measures endgame skill in isolation.

```csv
opponent,games,Bmoves,Bchecks,Bpromos,BlongCastle,Omoves,Ochecks,Opromos,OlongCastle,longN,longPts,promoN,promoPts,timeN,timePts
koivisto-8.0,100,7175,306,2,6,7216,758,48,7,38,3,45,0.5,0,0
stash-25,100,6478,684,112,4,6442,296,9,4,24,21.5,73,71.5,0,0
stash-30,100,6901,804,76,5,6879,403,19,5,34,29,61,50.5,0,0
stash-33,100,7059,724,37,3,7060,462,19,4,36,20.5,38,24,0,0
stash-37,100,6568,511,23,4,6579,519,22,5,30,10,36,13.5,0,0
blackmarlin-5.0,320,22050,1886,99,10,22052,1461,109,12,124,69,133,67,0,0
cadie-2.1,320,23593,2205,180,12,23611,1673,77,13,146,94,169,109.5,0,0
drofa-4.1.0,320,23613,1967,169,15,23621,1660,76,13,129,78,156,103,8,8
princhess-0.19.0,320,28041,3229,73,8,28060,1377,130,18,167,51,133,49,0,0
zangdar-2.30,320,22116,2207,192,6,22073,1582,73,37,111,75,173,123.5,0,0
all,2100,153594,14523,963,73,153593,10191,582,118,839,451,1017,612,8,8
```
