# V6 data-pipeline candidate, 2026-12-09

Keep the frozen 25M V5 run and its training recipe unchanged. This branch is based on `codex/n4-fast-export`, not the complete V5 C++ production binary. Transplant the data changes into an isolated copy of V5 only after local acceptance; do not start a second generator. No new Elo result is claimed.

## Changes

* Native chunk recovery replays each game index once instead of twice after native failure, rejects duplicate or out-of-range native output and bounds pending futures to four times the worker count. Existing game validation, teacher, caps and ordering contracts remain intact.
* `nnue_data.py verify --workers N`: parallel shard checks, same rules and SHA256 leakage IDs, exact sorted 32-byte digest index instead of per-row SQLite inserts. Full checksum and legality checks remain. No sampled audit. Default one worker for compatibility; select 4 or 8 on a quiet machine only after measuring RAM and elapsed time.
* `nnue_pack.py pack --workers N`: direct, cached FEN rank packing after source verification; same BTDATA1 bytes. Binary audit checks all records using NumPy and exact 25-byte network keys; no probabilistic filters. Checksum, split, game and dedup checks remain. Pack conversion still uses an in-memory Python set for global dedup, so peak RAM must also be measured before a larger dataset.
* `nnue_dataqc.py`: use raw BTDATA bytes instead of allocating NNUE/Torch feature tensors solely for QC. Keep D1–D6 policy, except D2 now fails closed if no opening keys were actually loaded (rather than passing an empty exclusion check). Optional `--bucket-diagnostics` reports strongly positive/negative scores versus eventual WDL separately by material bucket, including unknown labels. A disagreement does not prove a bad evaluation; investigate endgame and opponent errors, do not manufacture WDL or delete rows based on this report.

## Measurements (Linux CPU, one run, not the Ryzen 5700X)

| Operation | Baseline | V6 | Speedup |
|---|---:|---:|---:|
| FEN to BTDATA, 14,075 legal random-game FENs | 0.7984114 s | 0.09022386 s | 8.85x |
| Binary verification, 500,000 synthetic valid-format records | 1.96274034 s | 0.33846685 s | 5.80x |
| Full JSONL source audit, 50,000 unique quiet legal test positions, four workers | 6.89751534 s | 3.02705277 s | 2.28x |
| Full JSONL source audit, one worker | 6.89751534 s | 7.10712966 s | 0.97x |

FEN output byte-identical; binary and JSONL audit reports identical. The direct QC split-statistics implementation reproduces the previous formula results on 1,000 legal random-game samples; no matching Torch runtime benchmark was performed. Synthetic scores/records are only fixtures, never training data. No measured self-play NPS, GPU throughput, production ETA or Elo uplift. Thirteen offline regressions passed; optional full self-play integration was not run with a verified source commit in this environment.

## Local admission (after the current run is safe)

1. Copy the frozen production configuration and a representative immutable game snapshot into a separate worktree. Compare native game and sample bytes, export rows, BTDATA shard hashes, and all six gate results against the current V5 implementation (ignore provenance hashes that intentionally identify the changed tool). Check resume after an injected chunk failure.
2. Benchmark 1, 4, 8 audit workers and native 8/12/16 worker settings independently, reporting per-stage wall time, CPU utilization, peak resident memory, rows per second, result coverage, and end-to-end time. Do not mix with bot matches or GPU acceptance. No automatic change of worker count.
3. Run optional bucket diagnostics on train and validation. Compare N3/N4 with the same independent Lichess blunder regression suite and tablebase endgame holdout, keeping tablebase disabled for pure network comparisons. Report fixed-node accuracy and time-controlled SPRT; use unchanged corrected draw adjudication. Retain the proven baseline unless results justify replacement.
4. Adopt only after full local parity and speed measurements show a net benefit; keep old runner available for rollback. No `main`, active bot, active watcher or live data mutation from this branch.
