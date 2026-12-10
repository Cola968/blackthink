# N4 quality and blunder regression fixes, 2026-12-10

Base: claude/n4-combo 5252e16b2e07e6ea22beefef317e319a8c527169.
Separate development branch; no production changes and no external labels/networks.

## Confirmed bugs and fixes (always active)

1. Near rule-50 boundary, a low-clock TT mate was replayed on an identical
   board at halfmove 99, though the sole reply reaches halfmove 100.
   Old warm search: mate 2; old cold search: cp 986.
   The TT now uses a halfmove-specific salt at counters >=80, in main and
   quiescence search, while repetition keys remain unchanged. The horizon at
   halfmove 99 also searches all legal moves, without stand pat or SEE/delta
   pruning; quiet mates and irreversible pawn advances are not ignored.
   New warm and cold result: cp 0, for eager and LazyLegal; depth 2 also draws.
   A mate on the 100th halfmove and a quiet pawn reset both pass.
   Scope: selective protection near the boundary, not a proof of all
   graph-history interaction cases or exact clocks below 80.
2. Singular exclusion: RFP and razoring could return scores for an
   unrestricted position even when its only move was expressly excluded.
   Four failing direct tests (two heuristics, eager/lazy) now pass.
3. Changing NNUE or EvalMode was able to reuse an old evaluator's cached
   score. Evaluator revision changes invalidate TT and learned histories
   on the next search; two deliberately seeded stale-score regressions now pass.
4. A checkmated root returned the same score as stalemate. Direct score
   regression now returns -VALUE_MATE, with no legal best move.

## Additional experimental tactical guard (default OFF)

QMateGuard=1 retains direct mating captures otherwise removed by SEE or
delta pruning. Example FEN:
`R5rk/6p1/6Q1/8/8/2B5/8/K7 w - - 0 1`.
Qxg7# is legal; SEE reports -680 cp because a pinned defender is counted.
Without the guard qsearch finds a longer mate (score 31996 at ply 1);
with the guard it finds the immediate mate (31998). This is an independent
tactical counterexample, not a general SEE rewrite.

Actual N4, LazyLegal=1, same 16 MiB hash: five alternating depth-8 benches.
Both arms 361401 nodes; median NPS off 1059826, on 1012327 (~4.5% slower).
Fixed-node paired pilot with 12000 nodes/move, 40 pairs / 80 games, 7 workers:
32 W / 16 D / 32 L, no forfeits, all pairs split evenly, LLR 0. No detectable
game-level benefit in this set; the zero-variance interval is not a general
Elo estimate. Do not enable in production until a better cost/strength tradeoff
is demonstrated.

## Regression and actual N4 validation

- All five test groups pass: search, perft, UCI, NNUE KB, N4 safety.
- N4 safety has 15 passing checks, including actual network tactics:
  mate in 1, 2, 3, hanging queen, mate over stalemate, Fine 70 pawn
  zugzwang and mate in 16 (<=4M nodes). Frozen test cases from existing
  project regression suite. No external engine used for labels.
- Default N4 depth-8 benchmark exactly matches all eight best moves, scores
  and node counts of original branch: 363165 nodes. LazyLegal=1:
  361401 nodes. QMateGuard=0.
- Linux AMD EPYC 9V74, g++ 14.2.0, -std=c++20 -O3 -march=native -pthread.
- Original N4 H256 SHA256:
  f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1.
- Candidate binary SHA256:
  71e5e4ab7861e3b772b13400ba089f21e26bc185698d44e5d883abd2a6354e91.

## Release gate

Before local N4-Fast release: port these patches onto accepted integration
base, run test_search, test_perft, test_uci, test_nnue_kb and test_n4_safety
with the actual frozen N4 EvalFile. Rebuild Windows static binary and check
UCI start. No changes to running teacher/training processes. New tactical
guard remains disabled. No Lichess deployment was performed here; Linux
tests do not substitute for Windows or a time-control SPRT. No claim that
all possible chess blunders are eliminated.

For subsequent regression: add independently verified blunder positions
from the engine's completed Lichess games. No actual Lichess game PGNs
were accessible for this turn. Do not use any ongoing rated game.
d587352bc9752586ded5fbfd88a59a9f809336ee9af572844f3594860bcbf2ce  build/qguard-pilot.jsonl
b2ebef2ddb21687e4cd6867817a44657d01bc30883742588a3fc41f1386ccee8  build/qguard-pilot.pgn
