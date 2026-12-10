# TT-clock isolation experiment (2026-12-10)

Base: Claude's lazy-legal candidate, c2ce73f5c17da62c6beba98cde66d229314c632b.
This is an isolated opt-in experiment; no main release change, external code,
external NNUE, training labels or tablebase use. Do not mix with other new search
changes in a strength comparison.

## Reproduced defect

The repetition key intentionally ignores the halfmove clock. The current search
also uses that same key for the transposition table; therefore entries generated
with a different amount of time left before the 50-move limit can be reused.

Own reproducible KQK example:
- Warm the table with FEN `k7/3Q4/2K5/8/8/8/8/8 b - - 0 1` at depth 4.
  Result: mate -1, a8b8.
- Search `k7/4Q3/2K5/8/8/8/8/8 w - - 98 1` at depth 1 with searchmoves e7d7.
- The child is the same board at clock 99, with exactly one legal move a8b8;
  that reply reaches 100 halfmoves without mate. The engine's rule50 search
  policy scores it as a draw at depth 2 with a fresh table.
- Legacy warm depth-1 score: mate 2. Cold depth-1 score: cp 986.
  This is a genuine false cached mate, not a proof of the cause of earlier
  gameplay failures. A depth-1 static score is not itself a correct draw proof.

## Implementation and test

New UCI spin option TTClock defaults to 0 (unchanged). 1 uses a separate
deterministic salt for each halfmove clock in TT probes and stores, including
qsearch. 2 is a separate selective experiment: exact salts only at clock >=80.
Repetition keys remain unchanged. TT is cleared when mode changes even when
Search is used directly. No TT entry size or memory allocation change.

Mode 2 fixes the reproduced case while preserving sharing at ordinary clocks.
It does NOT fully isolate all transpositions at lower clock values; neither
mode solves general history-dependent search, null-move semantics or all
50-move evaluation errors. Treat both as separate candidate policies.

`test_tt_clock.cpp` uses real Search runs, validates the forced reply and
actual 100-halfmove state, checks warm/cold score equivalence at both experimental
modes, verifies actual mate on the 100th halfmove, and tests changing policy.
Compile and CTest target included.

Scratch Linux native C++20 build, classical evaluation:
| mode | warmed depth 1 | cold depth 1 | bench 5 nodes | bench 8 nodes |
|---|---|---|---:|---:|
| 0 | mate 2 | cp 986 | 55472 | 483675 |
| 1 | cp 986 | cp 986 | 56009 | 533838 |
| 2 | cp 986 | cp 986 | 55472 | 483675 |

Regression executable passed. Mode 1 increases ordinary bench node count by
10.37%; mode 2 retains the original total for this bench. This is not a timed
performance/strength result. No N4 Elo claims. Next gate: fixed-depth position
trace regression, N4 equal-time 10+0.1 SPRT with claim_draw=False, Syzygy off,
separate endgame tests spanning clocks 70–99, no forced score adjudication.
Prefer mode 2 for the first candidate; keep defaults off until a confirmed
non-regression and endgame benefit. Check NMP separately because null moves
reset the reversible-move counter to avoid scanning beyond the null move.

Additional verification: existing test_search, test_uci and test_perft suites
all passed with the default policy. Confirmed N3 H128 network loaded from
the existing verified local artifact: bench 8 mode 0 = 445544 nodes,
mode 1 = 438379, mode 2 = 445544. NPS single samples were noisy and are
not used for claims. N4 net not loaded in this scratch test.
