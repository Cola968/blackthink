# LmrCutoffCnt (default off): screen, 2026-12-25

**What it does.** With `LmrCutoffCnt=1` a late quiet move is reduced one extra ply when the child ply has already
produced more than 3 searched beta cutoffs (slot `ply + 1`; a node clears slot `ply + 2` on entry). The idea is a
publicly known search technique; the code is written for this engine, nothing was copied.

**Off parity** (`parity.py <base> <new> <gen13>`, base = commit 52fc134f): 200 random positions, classical and Gen13,
`go depth 8` and `go nodes 30000`: all info lines (score, nodes, PV) and best moves identical; bench 5 = 34018 on both.
On, at depth 8: about 23-25 % fewer nodes, 22-26 of 200 best moves differ.

**Screen (fixed nodes only, not a strength claim).** Candidate = 61a01e95 with the option on, baseline = 52fc134f.
Gen13 (SHA-256 134fc41cd6585f69...), Hash 16, 1 thread, 30,000 nodes per move, concurrency 4, g++ 13.3.0,
CMake Release, 4-core x86-64 cloud container, no GPU. 1,200 distinct openings (`openings.txt`, `make_openings.py`;
end positions checked against the bt-canon-1 holdout digests), each once with both colours.

```
python3 tools/sprt.py --candidate <new>/blackthink --baseline <base>/blackthink \
  --cand-opt EvalFile=<gen13> --cand-opt Hash=16 --cand-opt LmrCutoffCnt=1 \
  --base-opt EvalFile=<gen13> --base-opt Hash=16 --openings docs/research/lmr-cutoffcnt-20261225/openings.txt \
  --nodes 30000 --concurrency 4 --max-pairs 1200 --no-sprt-stop --state screen.jsonl --pgn screen.pgn
```

Result: 2,400 games, W/D/L 642/1270/488, penta [35, 273, 468, 351, 73], **+22.3 Elo, 95 % interval [+13.2, +31.5]**,
no time forfeits (`screen.log`, `screen.pgn.gz`).

**Not measured:** any time control, 40k+ or other node budgets, other nets, combinations with other options
(LmrCut, LmrFrac, MAX-A2 profile switches beyond the source defaults), multi-threading, PGO/LTO builds, the thresholds
other than 3. Both sides ran the source default search options; the only options set were EvalFile, Hash and the switch.
No default or champion change.
