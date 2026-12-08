# Blackthink V0.5 N2 / PR #16 WDL ablation

Status: updated after completed WDL ablation, direct fixed-node matches, and 3+0.03 / 10+0.1 candidate checks (2026-12-08, Europe/Berlin). WDL 10% remains unconfirmed; N2 remains the only evidence-backed N3 starting point.

## N2 data and frozen training recipe

- Existing N2 pack reused in place. No N2 data was regenerated.
- Format: BTDATA1, 913,178 training rows, 102,869 validation rows, 8 shards per split.
- Pack manifest SHA-256: `4107bfeb04c68d3f6405f7e6f2bce398b5a86c6bb143510b871f8b1ba958866a`.
- Initial weights: existing N1 selected QAT checkpoint, SHA-256 `4262b9589b59b803dca08504c37f905b822f8d097b4e62b15f9139514bf21c3a`.
- Architecture BT-A1 H=128, QAT, batch 16,384, 40 epochs, seed 2, AdamW LR 0.0001, final LR ratio 0.01, weight decay 0.1, 2,200 equal steps per arm.
- Runtime: RTX 4070, CUDA, PyTorch 2.15.0+cu132. Runs were sequential, with no overlapping training.
- Sweep implementation from PR #16 `codex/nnue-wdl-ablation` at `e3186c8`; trainer/exporter content hashes are preserved in `sweep-plan.json` only in the local execution archive. The report exposes the pack, checkpoint, and model hashes without host-specific absolute paths.

## Training and common validation metric

The archived N2 best checkpoint was evaluated alongside all final-step ablation checkpoints using the *same* validation split and evaluation lambda 0.0. This makes the MSE column comparable across the arms.

| Model | Training WDL lambda | Validation MSE at eval lambda 0 | Step | Checkpoint SHA-256 | Export SHA-256 |
|---|---:|---:|---:|---|---|
| N2 best | 0% | 0.001781829 | 2035 (best) | `7d01900a1006fa772528d4e3db160a233dc79b1f8791ea72d822fd27f4881caf` | `9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22` |
| Ablation | 0% | 0.001784306 | 2200 | `a64b6186ed00225feb3fecf5b8a626c352e1b23037daad78e29397a36b4badf1` | `3a12258d229a95302c3e8ec1b51fbaa5cc4f828c613521c462784a95d7d50398` |
| Ablation | 10% | 0.001863686 | 2200 | `a40c50adb9d654e9544b28cee0676d06a85710cfd6954c1bbc3fb31398df3a76` | `623e36afea445fb9a793598ab9ab28457c2c2689b4c8d23d144f3b4e6ca38552` |
| Ablation | 25% | 0.002296962 | 2200 | `7c61779f3eb858710b460f552222f34f81db484cad08ba2daa035ea36643fe69` | `506179a09af2c719a40e44cfbb063a6e4870743e744e1e4f8f89e9001b9bc8f6` |

Every candidate export passed the six-position engine parity check with zero mismatches. Float-versus-quantised validation covered 100,000 positions per candidate; maximum absolute error was 1.0554 cp (0%), 1.0002 cp (10%), and 1.0001 cp (25%).

## Fresh-opening pilot against N2

Harness: repository `tools/sprt.py`, paired colours, one worker, 10 unique balanced 8-ply openings, 1+0.01, same Release engine binary for both sides, Hash 16 MiB, network selected through UCI `EvalFile`, no forfeits. Twenty games per arm. Raw game states include both PGNs per pair and are stored beside this report.

| Candidate | W-D-L | Relative Elo vs N2 | 95% CI | SPRT |
|---|---:|---:|---:|---|
| WDL 0% | 8-6-6 | +34.9 | [-59.7, +135.0] | inconclusive, 10 pairs |
| WDL 10% | 10-6-4 | +107.5 | [-5.6, +249.7] | inconclusive, 10 pairs |
| WDL 25% | 8-7-5 | +52.5 | [-86.2, +211.5] | inconclusive, 10 pairs |

The 10% arm has the best pilot point estimate, but its interval includes zero and its common-lambda validation error is higher than N2. Its 50-pair / 100-game 1+0.01 confirmation produced 32/46/22 and +34.9 Elo [−18.0, +89.4], with SPRT inconclusive and zero forfeits. It is not selected as an improvement.

These are relative estimates against the local N2 baseline only. They are not an absolute Elo calibration, not a CCRL rating, and not an independent external rating.

## Independent N2 confirmation on fresh openings

N2 was re-tested against locally regenerated SEEQ with 50 paired, colour-swapped openings (Stockfish 16 suite seed 20261206, source indices 201–250; disjoint from the earlier N2–SEEQ 100-pair set). Conditions: 3+0.03, Hash 128 MiB each, one worker, same Release binaries and N2 `EvalFile`, no forfeits. N2 W/D/L was 46/32/22, +85.0 Elo with 95% paired-opening CI [+28.8, +146.1]. The preregistered SPRT H0=0 vs H1=+20, α=β=0.05, remained inconclusive at LLR +1.88 (bounds ±2.94). This fresh-opening result independently supports a positive N2 gain over SEEQ by its 95% interval; it does not produce an absolute rating and does not satisfy the sequential SPRT boundary.

Raw state and PGN are `n2-fresh-vs-seeq-3plus003.jsonl` and `.pgn`; the exact 50-opening input is `openings-n2-fresh-50.txt`. The earlier 100-pair N2 result is retained in `n2-seeq-baseline/`.

## Direct candidate checks against N2

The strongest pilot candidate (WDL 10%) and the WDL 0% control were compared directly against N2 using the same Release binary and UCI EvalFile option. At 20,000 nodes per move, 20 distinct balanced 8-ply opening pairs, colour-swapped, Hash 16 MiB, one match runner, the results were:

| Candidate | W-D-L | Relative Elo | 95% CI | Forfeits |
|---|---:|---:|---:|---:|
| WDL 0% | 13-13-14 | −8.7 | [−122.5, +103.3] | 0 |
| WDL 10% | 11-16-13 | −17.4 | [−105.7, +68.7] | 0 |

WDL 10% was also checked at 3+0.03 (10 paired openings, 20 games): 13/6/1, +240.8 Elo [+106.1, +518.3], SPRT inconclusive (LLR +1.37, boundaries ±2.94), zero forfeits; and 10+0.1 (10 pairs, 20 games): 8/11/1, +127.0 Elo [+24.7, +257.0], SPRT inconclusive (LLR +0.91), zero forfeits. These short clock samples are exploratory only and cannot establish a reliable gain. Combined with the negative fixed-node point estimate and inconclusive 100-game 1+0.01 result, WDL 10% is rejected as a confirmed improvement.

The fixed-node NNUE throughput check used 12 fixed positions and a 100,000-node target, sequentially after all match runs. N2 mean depth 8.00, mean actual nodes 68,847.6, mean NPS 532,190 and engine search time 0.1291 s (wall 0.1917 s). WDL 0%: depth 8.17, 80,606.3 nodes, 534,391 NPS, 0.1508 s. WDL 10%: depth 8.08, 71,633 nodes, 532,354 NPS, 0.1348 s. WDL 25%: depth 7.92, 68,826.7 nodes, 531,450 NPS, 0.1300 s. The actual node count stops at completed search iterations, so it can be below the 100,000 target. Search speed is effectively unchanged across nets. Raw measurements are in `fixed-node-performance.json`; positions and runner are `positions-12.fen` and `nnue_position_perf.py`.

## Release build and tests

- Release build: Clang 23.1.7 / llvm-mingw, CMake 4.5.1, Ninja 1.13.2, source build snapshot has no `.git` metadata, so no source commit is claimed.
- Release engine SHA-256: `7cb920f15170a97edd2d6177cee42b6dbaabb575c9b2ead69c6aafff1f822178`.
- CTest core (perft, search, UCI, SEE, NNUE): 5/5 passed.
- Full CTest: 6/7 passed. `nnue_train` passed; `sprt` failed only in its kill/resume test because Windows Python has no `signal.SIGKILL`. The other 11 SPRT unit checks passed. This Windows portability failure is preserved and was not patched as part of the benchmark task.

## PR #15 Lichess acceptance

The 24 PR #15 supervisor, clock and real-engine preflight tests passed. The wider legacy bot suite could not be collected in its existing virtual environment because `pytest` and `berserk` are absent. One authorized unrated casual 3+2 game was accepted; Blackthink played White and won when the opponent flagged. No game abort occurred in that game. The bot stayed available after it ended and accepted a second casual challenge before the stop request took effect; the supervisor was stopped, and no further Lichess tests will be started. The second game was stopped shortly after acceptance. Lichess connectivity later fell back to DNS resolution failure at `/api/token/test`. Root-cause correction for the historical abort incident is therefore not independently proven by this single completed game.

## N3 preparation status

N3 generation is underway as a resumable 250,000-game CPU job; the first 200 games passed export and data checks. The N2 source dataset remains untouched. The Claude native C++ generator and certification were not present in the available branches/workspaces, so the established Python generator was extended on this branch to set and hash the N2 EvalFile. Its 8-game smoke produced 308 samples and 223 filtered positions; game 0 was byte-identical on replay. A 100-game, four-worker pilot retained 2,385 positions in 19.7 s (305.0 games/min). A further 100 games at eight workers retained 2,363 positions, giving 4,748 total after 200 games (23.74 positions/game); the measured throughput was 487.1 games/min. Both pilot exports passed dataset verification and independent overlap audit against 169,383 N1 and 1,016,047 N2 positions: zero overlaps and zero candidate duplicates. The full job uses seed 20261208, 2,000 nodes, 16 MiB hash, 8 randomized opening plies, sample every 3 plies, max 300 plies, 8 workers, N2 network SHA-256 `9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22`, and Release engine SHA-256 `7cb920f15170a97edd2d6177cee42b6dbaabb575c9b2ead69c6aafff1f822178`. The 200-game yield projects about 5.94M filtered rows at 250,000 games (projection only); pack, full D1–D5, final overlap audit, and GPU training remain pending. The frozen N2 checkpoint is the only selected N3 starting point.

## Reproduction files

- `nnue_position_perf.py` and `positions-12.fen` define the post-match fixed-node benchmark. The recorded machine result is from the post-match sequential run; the first overlapping attempt was discarded.
- `openings-10.txt`, `openings-50.txt`, and `balanced_8ply_source_400.txt` preserve the opening inputs.
- `wdl000-vs-n2-20games.jsonl`, `wdl010-vs-n2-20games.jsonl`, `wdl025-vs-n2-20games.jsonl` preserve the 20-game pilot records.
- `wdl010-vs-n2-100games.jsonl/.pgn`, `fixednodes-20k-*.jsonl/.pgn/.summary.json`, and `tc-*-wdl010-vs-n2.jsonl/.pgn` preserve the 100-game confirmation and new direct checks.
- `n2-fresh-vs-seeq-3plus003.jsonl/.pgn` and `openings-n2-fresh-50.txt` preserve the independent N2 confirmation.
- `../tools/nnue_data.py`, `../tools/nnue_datagen.py`, and `../tools/nnue_exclusion_audit.py` are the network-conditioned resumable generator, exporter, and prior-data overlap auditor. Pilot raw records, filtered datasets, and checkpoints stay in the local execution archive; their hashes will be included in the completed N3 manifest/report.
