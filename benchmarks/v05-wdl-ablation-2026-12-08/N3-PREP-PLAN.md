# N3 five-million-position preparation plan

Status 2026-12-08: N2 selected as the sole evidence-backed starting network. The resumable 250,000-game N3 CPU generation is underway; 200 games passed pilot export and overlap audit. The existing N2 million-position pack is not being regenerated or modified. Direct WDL ablation checks did not confirm an improvement over N2. A fresh-opening N2 vs SEEQ check was positive by 95% paired CI but SPRT-inconclusive; full result is recorded in REPORT.md.

## Frozen inputs and target

- Target: at least 5,000,000 filtered, unique, labeled positions before an N3 training split; reserve 10% by complete game for validation.
- N2 demonstrated yield: 1,016,047 filtered positions from 44,992 processed self-play games, or about 22.58 retained positions/game. N3 pilot: 4,748 filtered positions from 200 games, or 23.74 retained positions/game after prior-set exclusions. The pilot projects about 5.94M filtered rows at 250,000 games (projection only); the run will continue until the final unique-row gate reaches 5M.
- The existing raw N2 jobs and pack remain available for provenance and duplicate exclusion, but must not be recopied into N3 as training rows.
- Source labels must come from the selected, hash-frozen N2 network (SHA-256 `9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22`) and a fixed Release engine (SHA-256 `7cb920f15170a97edd2d6177cee42b6dbaabb575c9b2ead69c6aafff1f822178`). Available local Claude branch snapshots contain no native C++ datagenerator or correctness/speed certification, so the established resumable Python generator was extended to configure and hash `EvalFile`. An 8-game smoke produced 308 samples / 223 filtered positions, game 0 replay was byte-identical, and the 100-game export plus the 200-game pilot passed dataset verification and independent prior-position exclusion audit. Throughput was 305.0 games/min at 4 workers and 487.1 games/min at 8 workers. Do not switch to a native generator until its source, parity, and throughput are recorded.
- Keep self-play sampling deterministic by seed and game index; randomize the first 8 plies, sample every 3 plies, cap at 300 plies, one engine thread per worker, 16 MiB hash. Run generation resumably and bound the worker queue.
- Use game-level split, position-wide deduplication, opening exclusions from N1/N2/strength-eval sets, and frozen score/check/mate/tactical filters matching N2. Record raw-game hashes and manifests.

## Gates before scaling and N3 training

1. D1: replay, game counts, all raw hashes, exported rows and packed rows reconcile.
2. D2: zero overlap with N1/N2/evaluation openings and prior train/validation positions.
3. D3: score direction, score bins and WDL labels are internally consistent.
4. D4: adequate material/side-to-move/phase coverage.
5. D5: no duplicate `position_id` across or within splits; train and validation are split by game.
6. Freeze selected network, engine, generator, filters, seed, pack manifest and all SHA-256 values before training.
7. Benchmark generation throughput on the local CPU with no active tournament/performance run. The measured eight-worker rate is 487.1 games/min; full raw generation is running at 8 workers and resumes by game index.
8. Start one RTX 4070 training process only after D1-D5 pass. Use the best demonstrated N2 recipe (BT-A1 H=128 QAT, WDL lambda 0, batch 16,384, seed 2, AdamW LR 0.0001, LR final ratio 0.01, weight decay 0.1); save periodic checkpoints, optimizer state, logs, config, and hashes outside the source corpus.
9. Compare each selected N3 checkpoint directly with frozen N2 and SEEQ on fresh, colour-swapped openings before calling any gain confirmed. Keep the N2 checkpoint untouched as the rollback baseline.

N2 lambda 0% is the selected procedure because it remains the best common-lambda validation baseline and no WDL candidate is a confirmed playing-strength improvement. This is a starting point for N3, not an N3 strength claim. Preserve all raw games and generation metadata for resumption and audit.
