# Lazy SMP and double singular extension (branch `claude/lazy-smp`, based on `claude/movegen-speed`)

## Design
- `setoption name Threads value N` (1..64, default 1). With 1 the search path is unchanged.
- N > 1: the main thread runs the normal search and decides the move. N-1 helper `Search` objects (own history, killers, evaluator state) search the same root with `infinite` limits and the shared transposition table. Helpers skip alternating depths (`(depth + id) & 1`, depth >= 4) for diversity and stop through a release flag that the main thread sets when it finishes (the GUI's `stop` flag is untouched). Node counts of all threads are summed in the result.
- Transposition table: each slot is two atomics, `kx = key ^ data` and `data`; a torn read fails the key check and counts as a miss. Single-thread behaviour is unchanged.
- `SEDouble` (default 0 = off): with Singular on, a double extension (ext 2) in non-PV nodes when the exclusion search fails low by more than SEDouble cp, at most 6 times per path.

## Verification status
| Check | Result |
|---|---|
| bench 5 / bench 8 / bench 6 with N3, defaults | 55,472 / 483,675 / 109,384 (identical to `claude/movegen-speed`) |
| `test_search`, `test_uci` | pass |
| 4-thread smoke test | legal bestmove |
| ThreadSanitizer, 4 threads, `go depth 13` from the start position (pinned to one core, so it exercises interleavings but not parallel speed) | 0 warnings; depth 13 reached, 1.74 M nodes |
| Strength of Threads > 1 | **not measured** |
| Elo of SEDouble | **not measured** (needs Singular on first) |

## Open
- Time-based SMP tests (1 vs 2 vs 4 threads at equal wall time) must run when the SPRT chain is idle; with 4 vCPUs shared with other tests they would be meaningless.
- The main thread's result is used as is; choosing the best thread by depth/score and sharing history are untested ideas.
- Single-threaded users (data generation, SPRT, CCRL 1-CPU) are unaffected.
