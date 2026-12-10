# N4 research: TT-backed pruning hint (2026-12-10)

Status: implemented and locally tested, **inconclusive for strength, default OFF**.
Base: claude/n4-combo, 5252e16b2e07e6ea22beefef317e319a8c527169.
No network, dataset, production configuration or main changes.

## Hypothesis
A sufficiently deep stored search bound can refine the NNUE-based input to reverse
futility and null-move pruning. Independently implemented using Blackthink's own
bound definitions. Source of the general idea: https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp
No Stockfish code, network or labels copied. The separate raw/corrected static
evaluation, history learning and improving flag stay unchanged. TT hint is
disabled at root, PV, check, excluded move, near mate bounds, halfmove >= 80,
or if either side lacks non-pawn material. Reject absent, depth-zero, too-shallow,
or mate scores; exact bounds refine either way, lower only up and upper only down.
This is a heuristic, not a proof of a safe cutoff. UCI: TTEval=0/1.

## Environment
Linux AMD EPYC 9V74, g++ 14.2.0, -std=c++20 -O3 -march=native -pthread.
N4 H256 SHA256 f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1.
Single-thread engines; 16 MiB hash. Paired existing local openings, 7 concurrent
games (runner concurrency counts paired workers); Syzygy not supported on this
base; no ponder. claim_draw=False, actual third occurrence/100 halfmoves.
Fixed-node matches, NOT Windows or equal-wall-clock qualification.

## Correctness
- Default-off N4 bench depth 8: 363165 nodes, all 8 scores, best moves and node
  counts identical to base binary.
- LazyLegal=1, TTEval=0: 361401 nodes.
- LazyLegal=1, TTEval=1: 321349 nodes (-11.08%); 8/8 identical best moves/scores.
- test_search, test_perft, test_uci, test_nnue_kb passed.
- test_n4_safety passed all 6 checks with each option state, including restricted
  root hash isolation, exact mate, same-colour bishops and promotion mate.
- New helper tests guard bound direction, depth, missing bounds and mate scores.

## Matched self-play
Same executable and N4 network in both arms; both LazyLegal=1, only TTEval differs.
No technical forfeits. 95% intervals reported by existing paired runner.
| Fixed nodes/move | Pairs | W/D/L | Relative Elo | 95% CI | LLR |
|---|---:|---|---:|---|---:|
| 6000 (pilot) | 24 | 19/11/18 | +7.2 | [-70.0,+85.3] | -0.04 |
| 12000 (disjoint openings) | 100 | 68/77/55 | +22.6 | [-18.2,+64.1] | +0.58 |

SPRT H0=0/H1=20 Elo, alpha=beta=.05, bounds +/-2.94. Both inconclusive.
Pilot and follow-up are distinct tests, not a pooled rating.
No production promotion, no teacher change. Next: larger predeclared paired
STC followed by LTC on the actual integrated N4-Fast and Windows host.
Do not repeat already completed LazyLegal tests.

## Reproduction
Use the existing project paired runner with the same N4 path and an identical
opening file; --candidate and --baseline both point to the compiled candidate.
Pass --cand-opt TTEval=1 --base-opt TTEval=0, identical EvalFile,
LazyLegal=1 and Hash=16 on both arms; --nodes 6000 --max-pairs 24 --min-pairs 24
for opening indices 0..23. For the follow-up, skip the first 24 opening lines,
then --nodes 12000 --max-pairs 100 --min-pairs 40. Use --concurrency 7,
fresh --state and --pgn files. Existing runner: actual draws only, no claim draw.
Hashes of local evidence below. Compact pair points allow the final counts
to be independently recomputed.

### pilot

Pair points (0/1/2 = loss/draw/win per game, ordered by pair index):

`22 10 10 12 02 21 02 00 10 02 21 22 02 02 00 10 20 02 10 11 21 20 20 22`

### holdout

Pair points (0/1/2 = loss/draw/win per game, ordered by pair index):

`01 11 01 10 20 21 20 22 21 20 10 00 10 20 11 00 02 11 00 22 21 11 02 00 21 22 12 11 01 02 21 22 11 00 21 11 21 22 22 20 00 02 12 21 01 11 12 01 21 00 10 21 12 12 02 12 22 01 11 22 21 11 12 22 22 12 21 11 01 00 01 22 10 11 21 02 02 00 21 21 02 00 01 12 11 01 01 21 22 21 11 00 22 10 12 01 21 21 01 10`

- `build/pilot.jsonl`: `8e13c1065eb6c56280e3ae255cd540e77078e14d51aeb587711335dbe6af1992`
- `build/pilot.pgn`: `4d5c1f53ae030298543bc581520026617f76701f1671efeb8542630e74ba9ff2`
- `build/holdout.jsonl`: `754b36b52e74d116ceaa53199316eea4e00e009b6a970941a32b6311b918df2f`
- `build/holdout.pgn`: `7aa207682fb6af043155793e1b5e752fe06cf6b73fb2f29de8bd69bd9f9b5445`
- `build/main`: `fb6207633016e74d811939abd3a786449a5befe83f9afda1880d51aecd98d5d6`
- `build/openings-holdout.txt`: `76621a941adf0d86302dca2f4124db6160609f9b9bfb56808e01fc13fdeb505a`

Original 400-opening file SHA256: b8615e556f710fe0948e84fedea0df223547a316f076c7c0a8dc739fe7466304.

## Further research (NOT implemented here)
- Improve the RFP margin using the existing improving flag and uncertainty in
  correction history; independent experiment, not combined with TTEval initially.
- Pawn-structure-conditioned move history, distinct from existing pawn correction
  history; inspect memory cost and avoid copying implementation.
- Improve move ordering from static evaluation change across a quiet move;
  only after HistGravity is individually confirmed. Exclude null moves, checks,
  captures and singular-exclusion learning.
- Audit RFP and razoring during excluded-move singular verification: currently
  these early heuristics can execute even with an exclusion; test independently.
- Audit checking capture pruning in qsearch; SEE estimates material exchange,
  not mate or other forcing consequences. Keep option and mate/promotion guards.

References for research concepts:
- https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp
- https://github.com/official-stockfish/Stockfish/blob/master/src/history.h
- https://www.chessprogramming.org/Delta_Pruning
