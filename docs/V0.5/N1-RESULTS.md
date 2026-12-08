# N1 results — first own network (BT-A1, H = 128, 109,782 filtered positions)

Date 2026-12-07. Plan and pre-registered criteria: [`N1-PLAN.md`](N1-PLAN.md) (amendments 1-3 document every change made after the first look at data or results).
Elo values are relative differences between Blackthink builds (one decimal, 95 % CI); nothing here is an absolute rating and nothing is a claim of improvement.

## Result in one paragraph
**N1 is much weaker than the accepted V0.4 build (`seeq`, `916d339`): −107.5 Elo [−149.5, −68.4] after 115 pairs (230 games), SPRT H0 accepted (FAIL).** The pipeline works end to end
(own self-play data → pack → own trainer → BTNN export → engine, engine == Python reference, no forfeits), but the net is far from the tuned classical evaluation, two of the pre-registered
data/quantisation gates failed (D5, Q3), and therefore **the scaling to 1 M positions was not started** (rule in `N1-PLAN.md`). Nothing was adopted; `main` and `claude/blackthink-v0.4-seeq-rc` are unchanged.

## Engine used, and what had to be fixed on the way
| | |
|---|---|
| V0.4 baseline (SPRT) and data generator origin | seeq `916d339144f12a8317fc1aa330f6355280ac1936`, binary SHA-256 `8e54ebefa9a13ef5dfa053354aae10ff516c73c79cda9b958c14e70688f9dff7`, `bench 5` = 55,472 |
| data engine / SPRT candidate | `claude/nnue-v05` commit `a6c0445` build (`bench 5` with empty `EvalFile` = 55,472 = seeq), SHA-256 `4a95fb8ae5981a988d2418a1fb43b95d11fad221d14d7dd6e50dd37a096e595c` |

Two engine defects were found by the data run (details and evidence: `PIPELINE-REVIEW.md` items 10 and 11, raw traces in `docs/test-logs/v0.5/n1-data/`); both fixes are on `claude/nnue-v05` only:
1. `go nodes N` could stop before depth 1 completed (no `info` line, unsearched move). First N1 run (`n1-run`) stopped at game 131 of 6,500. Fix: a node limit applies only after depth 1.
2. **UCI output race (pre-existing in seeq)**: `std::cin` was tied to `std::cout` while `sync_with_stdio(false)`; the reader thread flushed `cout` without the output mutex while the search thread wrote
   `bestmove`, so lines could be written twice (captured: the same `bestmove` twice in the engine's stdout while the engine logged one send). A duplicated `bestmove` is taken as the answer to the next
   `go` (illegal move = forfeit in a game). Observed 4 times in about 11,000 replayed self-play games with the binary that had only fix 1 (about 1 per 2,750 games). Fix: `Uci::loop` unties the input.
   With the fixed binary: 6,500 regenerated games + 1,713 stress replays = 8,213 games, **0 failures** (≈ 3 expected at the old rate, so P(0 | old rate) ≈ 5 %: supportive, not a proof; the cause is established
   by the captured duplicate, not by the statistics).
   **Recommendation to the owner: carry this one-line fix into the V0.4 line before any release** (not done: the accepted base stays untouched).
All 6,500 games of the regenerated run (`n1-run3`, fixed binary) are byte-identical in `moves`/`samples`/`result` to `n1-run2` (patched only for fix 1) and, for games 0-199, to the seeq binary, so
neither fix changed any data; the data are reproducible from `config.json` (`docs/test-logs/v0.5/n1-data/n1-run3.config.json`).

## Data (`n1-pack3`, manifest `c6f13684e34f3840fbce356c33721820ccc2a4d0baad368c129543890c5c3037`)
6,500 games (seed 4242001, 2000 nodes, 8 random plies, sample every 4 plies, 4 workers, 23.4 min), 179,256 sampled positions → 109,782 after the Codex filters (check 17,099, tactical best move 36,314,
|score| > 1000 cp or mate 14,447, duplicates 1,468, unfinished 146 removed) → train 99,023 / validation 10,759 (5,785 / 640 games, split by game). Full report: [`n1/dataqc.md`](n1/dataqc.md).

| gate | result |
|---|---|
| D1 pack verifies, no game/position in both splits | PASS |
| D2 no opening-set position in train | PASS (0 of 3,178) |
| D3 labels sane (Spearman of score bin vs mean result) | PASS (Spearman 1.0 over 10 bins; mean result for the side to move, win = 1, draw = ½: 0.03 at ≤ −900 cp … 0.95 at ≥ +900 cp) |
| D4 bucket coverage (weak < 500 rows) | PASS (none weak; smallest bucket 5,386 rows) |
| **D5 no duplicate positions inside train** | **FAIL: 4 rows** (same placement and side to move, different castling rights, always within one game; Codex's key includes castling/ep, the BTDATA key does not) |

Additional finding (not a gate): **all rows are white-to-move** (8 random plies + `--sample-every 4`). The network is colour-symmetric so this does not bias the loss, but it halves variety; use an odd sampling step next time.

## Training (CPU, this VM; no GPU process was started at any point)
`tools/nnue_train.py`, H = 128, batch 1024, AdamW (weight decay 0), cosine lr to 1 %, seed 1, deterministic. Every run that was started is listed (raw configs/metrics: `docs/test-logs/v0.5/n1-train/`).
Selection metric (amendment 3): validation MSE against the score target at the final epoch, `val_score_mse` (the trainer's own `val_loss` is not comparable across lambda).

| run | lr | lambda | epochs | train rows | val_score_mse (final) | val_result_mse | trainer val_loss: best epoch / value |
|---|---|---|---|---|---|---|---|
| `lr0.001_lam0.0` | 0.001 | 0 | 60 | all | 0.002636 | 0.1106 | 12 / 0.00231 |
| `lr0.001_lam0.25` | 0.001 | 0.25 | 60 | all | 0.006596 | 0.1100 | 10 / 0.01060 |
| `lr0.003_lam0.0` | 0.003 | 0 | 60 | all | 0.003191 | 0.1112 | 6 / 0.00234 |
| `lr0.003_lam0.25` | 0.003 | 0.25 | 60 | all | 0.009156 | 0.1140 | 3 / 0.01107 |
| `lr0.01_lam0.0` | 0.01 | 0 | 60 | all | 0.003001 | 0.1108 | 3 / 0.00241 |
| `lr0.01_lam0.25` | 0.01 | 0.25 | 60 | all | 0.009434 | 0.1148 | 2 / 0.01140 |
| `lr0.001_lam0.0_ep8` | 0.001 | 0 | 8 | all | 0.003510 | 0.1149 | 8 / 0.00351 |
| `lr0.001_lam0.0_ep15` | 0.001 | 0 | 15 | all | 0.002300 | 0.1111 | 15 / 0.00230 |
| **`lr0.001_lam0.0_ep25` (N1)** | 0.001 | 0 | 25 | all | **0.002275** | 0.1106 | 18 / 0.00227 |
| `curve_shards2` | 0.001 | 0 | 25 | first 2 of 8 shards (≈ 25 %) | 0.009229 | 0.1264 | 25 / 0.00923 |
| `curve_shards4` | 0.001 | 0 | 25 | first 4 of 8 shards (≈ 50 %) | 0.002910 | 0.1126 | 25 / 0.00291 |

Observations (no cherry-picking: the table is complete):
- All 60-epoch runs **overfit** (best validation epoch 2-12 of 60); shortening the schedule helped (60 → 25 epochs: 0.002636 → 0.002275, −13.7 %). lambda = 0.25 is clearly worse for the score target and not better for the result target.
- Differences between the best three runs (0.002275 / 0.002300 / 0.002636) are small; with one seed per setting, no seed-variance estimate exists, so the choice of N1 among the two best is not strongly supported.
- Learning curve (same recipe, 25 epochs, fewer rows ⇒ proportionally fewer optimiser steps — a confound): validation MSE at 100 % vs 50 %: −21.8 % (0.002910 → 0.002275) ≥ the pre-registered 5 %,
  i.e. the net is data-limited (25 %: 0.009229, undertrained as well).

## Export and quantisation (`nets/blackthink-n1.bnn`, SHA-256 `08606ae2a3f8d11075d1ad64b372cf549abd37a4b64d4baa3a6bac51a6753913`, 201,120 bytes; report [`n1/export-report.json`](n1/export-report.json))
| gate | result |
|---|---|
| Q1 engine loads the file | PASS |
| Q2 engine == Python integer reference | PASS (0 mismatches on 6 positions; plus the 62-position tests of `test_nnue_train.py`) |
| **Q3 float vs quantised on the 10,759 validation positions: mean ≤ 5 cp and max ≤ 60 cp** | **FAIL: mean 8.2 cp** (max 37.4 cp passes, p99 26.3 cp) |

Cause of the Q3 failure (arithmetic, not a bug): the contract fixes `QB = 64`, so output-layer weights have a resolution of 1/64; the trained weights are small (quantised range −20…18 of ±128 allowed),
so the rounding error per weight (±0.0078) summed over 256 inputs gives about 0.03 in output units ≈ 10 cp, matching the measured 8.2 cp. The threshold was **not** loosened. Options for a next net (each
needs its own pre-registration): quantisation-aware training of the output layer, or a contract revision with a larger `QB` (the loader bound `|W1q| ≤ 128` would have to be re-derived).

## Strength: N1 vs seeq (`docs/test-logs/v0.5/matches/N1_n1_vs_seeq.{txt,pgn,state.jsonl}`, manifest `n1/sprt_manifest.json`)
3+0.03, 3 games in parallel on this 4-vCPU VM (no other load), 1 thread, default hash, `balanced_8ply.txt` in order, paired colours, `--min-pairs 30`, H0 0 / H1 +10 Elo, α = β = 0.05, ≤ 400 pairs.

| | pairs | games | W / D / L (N1) | relative Elo (95 % CI) | LLR (bounds ±2.94) | forfeits |
|---|---|---|---|---|---|---|
| decision point (ordered replay) | 113 | 226 | pentanomial [30, 32, 31, 14, 6] | **−104.5 [−146.7, −65.1]** | −2.97 | 0 / 0 |
| all finished pairs | 115 | 230 | 53 / 55 / 122 | −107.5 [−149.5, −68.4] | −3.12 | 0 / 0 |

Verdict: **H0 accepted (FAIL)**, audit by `sprt_replay` "all consistent". Because N1 is a clear loss, the replication N2/N3 of `SPRT-PLAN.md` was not run (it is only run when N1 is not a clear loss);
the run is the complete strength evidence for N1 and is not repeated or extended.
NPS context (`bench 5`, quiet VM, 3 repeats; noisy, not a benchmark): classical 244-301 k nps, N1 283-316 k nps (60,049 nodes vs 55,472: different eval, different tree); scalar kernels 258 k nps.
So the loss is evaluation quality, not speed.

## Why N1 is weak (analysis, not proof)
1. Data: 99 k training positions for ≈ 100 k parameters; strong overfitting and a learning curve that is still steep (−22 % validation error from 50 % → 100 % data).
2. Labels are 2000-node scores of the classical evaluation with search noise; the net can at best approximate that evaluation at low depth, and it never saw the positions that matter most in games (only
   sampled every 4th ply, quiet positions only, |score| ≤ 1000 cp).
3. Quantisation error of ~8 cp mean (Q3), which is comparable with the evaluation differences between sound moves.
4. White-to-move-only sampling and a first-shot hyper-parameter search (9 runs, 1 seed each).
None of these is verified by an ablation here; the next step would test them one at a time.

## Consequences / next steps (proposals; nothing is started)
- **Scaling to 1 M positions: not started** — gates D5 and Q3 failed (rule in `N1-PLAN.md`). Before any larger run, pre-register: pack-level de-duplication on the stored key (D5), odd `--sample-every`,
  quantisation-aware output layer or contract revision (Q3), then generate ≈ 1 M filtered positions (≈ 59 k games ≈ 3.5 h on this VM's 4 workers; or on the owner's PC) and train on the owner's RTX 4070 with
  `GPU-RUN.md` (one GPU process at a time, only after the owner re-confirms with a concrete run; the earlier general approval is recorded, no GPU process has been started).
- Carry the UCI-flush fix (and, if wanted, the node-limit fix) into the V0.4 line; ask Codex to compare `nnue_datagen.py` with their `work/nnue-parallel-workers.patch` and to review WP1-6 and this result (`CODEX-COORDINATION.md`).
- Independent re-measurement of N1 by Codex on their machine would be a useful cross-check but is not needed to see a −100 Elo gap.

## Update 2026-12-08
Independent N1 report of Codex (`7fa4b14`) reviewed, corrections integrated and N1 data replicated with QAT: see `QAT-REVIEW.md`. Short: Q3 of the original QAT run was not a quantisation-quality measurement, D5 was tautological, sampling parity fixed; replication nets are −54 … −122 (QAT ≈ +40 in the point estimate, not significant) Elo vs seeq (Codex' −9.1 not reproduced). The decision above (no scaling) stands.
