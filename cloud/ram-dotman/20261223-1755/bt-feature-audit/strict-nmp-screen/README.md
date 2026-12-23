# NMPSparseVerify under strict node accounting: 512-game predeclared screen
Base MAX 39f631be163c849088ffe4aa9b77fdf59b7fd0fe, default-off NMPSparseVerify patch plus identical strict node overlay on isolated source. Same binary for treatment and control, classical only, same documented MAX option subset, one thread/16MiB hash fresh each game. StrictNodes=1 in both; only NMPSparseVerify differs. No authenticated champion weights, no production comparison. PLAN.md locked two strata of 128 pairs each, 5k strict counted visits per move, 300-ply cap, no outcome stopping. Fresh normalized FENs deduplicated against 490 earlier local research starts; no sealed inventory accessed. Normal starts random quiet pawn/minor 8-ply legal sequences; sparse starts balanced material K+same nonpawn+2P vs K+same nonpawn+2P, random valid positions, not necessarily reachable, mechanism-focused. Reproducible seeds and exact FENs stored.

| Stratum | Games | Candidate W/D/L/censored | Score | Pair-bootstrap 95% |
|---|---:|---|---:|---|
| Normal openings | 256 | 85/82/89/0 | 49.21875% | 47.85156–50.39062% |
| Sparse positions | 256 | 84/83/89/0 | 49.02344% | 47.26562–50.58594% |

No demonstrated general playing-strength benefit (point scores both slightly below neutral, intervals both include 50%). Do not promote or report new Elo. Both strata completed as planned, 104.590s wall (not exclusive NPS evidence). All 46,301 moves and termination claims independently verified by python-chess 1.11.2. Zero strict-node budget violations, zero incomplete depth1 legal fallbacks, zero censored games, no silent exclusions. Per-search harness checked position/FEN/hash/key stack count and restored NMP guard. It would have failed on a budget or legal/state violation.

| Mechanism evidence | Normal | Sparse |
|---|---:|---:|
| Attempts | 45,885 | 49,964 |
| Confirmed | 45,417 | 49,286 |
| Rejected | 380 | 584 |
| Interrupted | 88 | 94 |
| Active candidate games | 188 | 179 |
| Actual reject games | 63 | 42 |
| Mean completed-depth candidate/control | 8.611 / 8.622 | 13.324 / 13.381 |
| Candidate/control nodes | 84,648,618 /84,658,796 | 29,404,064 /29,418,731 |

Control diagnostic counters zero. Verified sparse false-cutoff correction in prior NMP targeted oracle still stands; this larger classical match provides no strength reason to prioritize production adoption. Prefer authenticated champion fixed-node/time-control confirmation only after other priorities, or a more selective verification design grounded in independently verified WDL cases. Not an authenticated production recipe or representative opponent benchmark.

Reproduce from directory:
```bash
PYTHONPATH=/workspace/scratch/972cfbcc380e/blackthink-audit/.deps python generate.py
for c in position movegen eval search see tt uci nnue sha256 evaluator; do g++ -std=c++20 -O3 -DNDEBUG -pthread -Isource/src -c "source/src/$c.cpp" -o "build/$c.o"; done
ar rcs build/libbt.a build/*.o
g++ -std=c++20 -O3 -DNDEBUG -pthread -Isource/src screen.cpp build/libbt.a -o screen
(time timeout 280 bash run.sh) >run.log 2>&1
PYTHONPATH=/workspace/scratch/972cfbcc380e/blackthink-audit/.deps python validate_analyze.py | tee validation-summary.log
```
Artifacts: plan/seed generator, FEN lists, binary/source hashes, per-move/paired game TSVs, validation script/report, summaries. All private in Dot cloud; no GitHub writes, local-PC use or GPU.
