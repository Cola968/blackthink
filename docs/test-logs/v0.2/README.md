# V0.2 test logs

Code under test: commit `a112890` on `claude/search-v02` (these logs were committed afterwards).
Environment: see `environment.txt` (GCC 13.3, CMake 3.28, 4-thread Intel Xeon @ 2.30 GHz, Linux).
Build: CMake `Release` (`-O3 -DNDEBUG`), no extra flags. Engine is single-threaded, no hash table
(TT is planned for V0.3), no GPU.

## Unit / regression tests (`tools/run_tests.sh docs/test-logs/v0.2`)
| Log | Content | Result |
|---|---|---|
| `build_release.txt` | Release build | no warnings (`-Wall -Wextra`) |
| `ctest_release.txt` | perft (14 suites incl. startpos d5, Kiwipete d4, CPW 3-6), search (30 checks), uci (28 checks) | 3/3 passed |
| `ctest_asan_ubsan.txt` | same tests under AddressSanitizer + UBSan | 3/3 passed |
| `test_uci_tsan.txt` | UCI tests (search thread, stop, ponder) under ThreadSanitizer | passed, 0 TSan warnings |
| `bench_depth5.txt` | `blackthink bench 5`, 8 positions | 1,548,873 nodes (deterministic; use as regression signature) |

Tactical expectations in `tests/test_search.cpp` (mates in 1/2/3, threefold-repetition escape,
50-move draw, stalemate avoidance) were cross-checked with Stockfish 16 at depth 20 via python-chess.

## Functional game tests (`tools/match.py`)
Purpose: prove that complete games over UCI work (protocol, legality, termination, clock
handling, pondering). python-chess validated every move; the harness kept independent clocks.

| Log / PGN | Opponent | TC | Games | Blackthink W/D/L | Terminations |
|---|---|---|---|---|---|
| `match_vs_sf16_skill0` | Stockfish 16, `Skill Level=0`, Threads 1, Hash 16 | 10+0.1 s | 10 | 8 / 0 / 2 | checkmate 10 |
| `match_vs_sf16_elo1320` | Stockfish 16, `UCI_LimitStrength`, `UCI_Elo=1320`, Threads 1, Hash 16 | 10+0.1 s | 10 | 10 / 0 / 0 | checkmate 10 |
| `selfplay_ponder` | Blackthink 0.2 itself, both sides pondering | 5+0.05 s | 4 | (self-play) | checkmate 3, threefold 1 |

Openings: first 5 lines of the `OPENINGS` list in `tools/match.py` (4 plies each), each played
with both colours. Time forfeits: 0. Illegal moves: 0. Both matches vs Stockfish ran in parallel
on the 4-thread machine; the self-play run overlapped with the Elo-1320 match.

**Interpretation / uncertainty:** these are Stockfish's weakest settings, 20 games total, with no
SPRT or confidence bounds; the sample is far too small and the opponent too artificial for any
rating statement. No Elo or playing-strength claim is made for V0.2. Note that Stockfish's
`UCI_Elo` is calibrated against its own rating pool and is not comparable to human ratings.

## Known limitations (intentional for V0.2)
- No transposition table, null move, LMR or aspiration windows (V0.3 per roadmap).
- Quiescence search does not detect repetitions or the 50-move rule.
- Repetition: a repeat inside the search path counts as a draw (twofold); a repeat of a
  pre-root game position needs a real threefold.
- Insufficient material: only K vs K and K+minor vs K.
- Evaluation tables are untuned rule-generated guesses.
- `go mate N` caps the depth at 2N+1 plies and stops when a mate in ≤N is found; it is not an
  exhaustive mate solver.
