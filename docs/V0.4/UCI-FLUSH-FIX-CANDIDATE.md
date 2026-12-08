# V0.4 correction candidate: UCI output race (duplicate `bestmove`)

Status: **candidate only**. Not merged, `main` untouched. Base is the accepted V0.4 SEEQ commit `916d339`, which stays
unchanged. Whether and how this goes into a V0.4.x release is the owner's decision.

## Defect

`Uci::loop` reads from `std::cin`. By default `cin` is tied to `cout`, so every read flushes `cout` from the **input
thread without holding `out_mtx_`**, while the search thread writes `info`/`bestmove` lines under that mutex. With
`sync_with_stdio(false)` the stream buffer is not thread-safe, so the unlocked flush races the locked writes and can
duplicate (or drop) buffered output.

Observed during the N1 data generation (about 2,750 games, 4 workers): one engine printed `bestmove` twice for one `go`.
A GUI/harness reads the duplicate as the answer to the next `go`. Rate roughly 1 in 2,750 games (about 1 in 3e5
searches). The same defect exists in V0.4 SEEQ `916d339`.

Evidence (branch `claude/nnue-v05`, `docs/test-logs/v0.5/n1-data/`): `flush-race_engine-stdout-tee.txt` (tee-captured engine
stdout with the duplicate line), `flush-race_engine-stderr.txt`, `flush-race_trace_python-chess.txt`.

## Fix

One line at the top of `Uci::loop` (`src/uci.cpp`): `in.tie(nullptr);`. `Uci::send()` already flushes under the mutex, so
the tie is redundant. Regression test in `tests/test_uci.cpp`: after `loop` the input stream is no longer tied to the
output stream. This is deterministic; the race itself is not deterministically reproducible, so the test guards the cause
(the tie), not the symptom.

**Not included:** the node-limit fix (`first_iteration_done_` in `check_limits`: `go nodes N` with a tiny N could stop before
depth 1 completed). That is a search change and lives on `claude/nnue-v05`; it changes node-limited play and is therefore
kept out of this candidate. `go depth`/time-managed search behaviour is unchanged.

## Gates (branch `claude/v04-uci-flush-fix`, `tools/run_tests.sh`, logs in `docs/test-logs/v0.4/uci-flush-fix/`)

| Gate | Result |
|---|---|
| Release ctest | 5/5 passed |
| ASan + UBSan ctest | 5/5 passed |
| TSan `test_uci` | all passed (incl. the new check) |
| `bench 5` | 55472 nodes, identical to the 916d339 baseline (search unaffected) |

## What is not shown

No strength test was run: the change does not touch search or evaluation (bench node count identical), so no Elo
statement is made or needed. No claim is made that the race is *eliminated* in the field, only that the unlocked flush
cause is removed; a long soak run (e.g. >10,000 games, count duplicate `bestmove`) would be the confirmation and has not
been done.
