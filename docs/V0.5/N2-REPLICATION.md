# N2 — independent replication of playing strength (Claude), 2026-12-08

Net: `n2-v0.5-h128-qat.bnn`, SHA-256 `9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22`
(source: Codex branch `codex/n2-data-2026-12-08` @ `6eca1f1`, archives 06–08). Pre-registration: `STRENGTH-PLAN.md` Amendment 5 (written before the first game).
All numbers are **relative Elo between Blackthink builds** (N2 vs the SEEQ binary), 95 % CI from the pentanomial pair distribution; no absolute/CCRL value.

## 1. What was checked and what it shows
| question | result |
|---|---|
| archive integrity | zip SHA-256 of archives 06/07/08 = UPLOAD-MANIFEST; net SHA-256 = N2-RESULTS.md; BTNN checksum accepted |
| loads in this engine | `EvalFile loaded: hidden 128` (dev build and c0bc11a PCR binary) |
| integer parity | Python reference vs C++ `eval`: 0 mismatches / 3,000 sampled positions, both builds (`n2-replication/compat_*.json`, `tools/n2_compat.py`) |
| **export step reproduced** | my exporter (`tools/nnue_export.py`) run on Codex' archived `best_checkpoint.pt` + `dataset-packed` writes a `.bnn` with **identical SHA-256** `9fe615fa…982b22`; Q3-FID max 1.0000854 cp (≤ 1.1), integer val_score_mse 0.00178153 (plain-float reference 0.00181333), engine cross-check 0 mismatches (`n2-replication/reexport_report.json`). Ran once at nice 19 on an otherwise idle core while a timed match was running (single-thread, ≈ 1 min). |
| **playing strength reproduced** (this document, §2) | N2 > SEEQ with SPRT H1 accepted at 1+0.01, 3+0.03 and 10+0.1; 0 forfeits |
| training reproduced | **not done / not possible in full** (§3) |

## 2. Strength replication (fresh openings, independent harness)
Candidate: PCR/c0bc11a build (V0.4 search, default options) with `EvalFile=N2`; baseline: my SEEQ binary (`8e54ebef…`, classical eval, same search). Hash default for both, 1 thread.
Openings `balanced_8ply.txt` (400; 0 overlap with the 100 openings Codex played, all of which are in `balanced_8ply_confirm.txt`), colour-reversed pairs, concurrency 3,
`tools/sprt.py` SPRT H0 0 / H1 +10 Elo, α=β=0.05, ≥ 30 pairs, ≤ 400 pairs. One timing-sensitive job at a time (no other load; the exception in §1 is a ≈ 1 min niced job). Logs: `docs/test-logs/v0.5/pcr/N2_vs_seeq_*.{txt,state.jsonl,pgn}`.

| TC | pairs / games | W/D/L (N2) | Elo (95 % CI) at stop | SPRT | forfeits | wall |
|---|---|---|---|---|---|---|
| 3+0.03 | 128 / 256 | 129/67/60 | +96.0 [+60.8, +133.2] | H1 accepted at pair 126 (LLR +2.97) | 0 | 690 s |
| 10+0.1 | 83 / 166 | 79/63/24 | +119.6 [+79.2, +163.5] | H1 accepted at pair 81 (LLR +3.01) | 0 | 1,541 s |
| 1+0.01 | 190 / 380 | 182/96/102 | +74.3 [+43.8, +105.9] | H1 accepted at pair 188 (LLR +2.97) | 0 | 349 s |

**Verdict: N2 is confirmed** by the Amendment-5 criterion (H1 at 3+0.03 and 10+0.1, no forfeits; also at 1+0.01).

Reading the numbers correctly:
- The three Elo values come from *sequentially stopped* tests; early stopping at a bound inflates the point estimate. They are for sign/significance, not for magnitude.
  Codex' fixed-100-pair runs (different openings, Windows release binary `8d4bf738…`, SEEQ rebuilt from 8b3ed66 = `6d6aadb3…`, Hash 128 MiB) give +74.1 [+34.5,+115.6] (1+0.01), +52.5 [+15.3,+91.0] (3+0.03), +100.0 [+60.2,+142.5] (10+0.1).
  The intervals overlap at every TC; my 3+0.03 point estimate is higher than Codex'. **Different matches are not pooled and not averaged.** A fair magnitude statement is "clearly positive, of the order of +50 to +100 Elo vs SEEQ at these short time controls", nothing finer.
- Differences between the two setups that are not controlled: engine build (Linux/c0bc11a vs Windows release), SEEQ binary (mine is the original V0.4 acceptance binary, Codex rebuilt from the same source commit), Hash size, openings, hardware.
- The 1+0.01 decision-point value (+74.1) equals Codex' 1+0.01 point estimate by coincidence; nothing is inferred from that.

## 3. Playing-strength reproduction vs reproduction of training
- **Reproduced:** the strength of the *published net* (net file → engine → games), independently built harness/engine, fresh openings; and the **export** of that net from Codex' archived best checkpoint (byte-identical file).
- **Not reproduced (and not claimed):** the *training run itself*. The archive contains the 1.016 M-position pack, the final and best checkpoints, config, metrics and logs, but the N1 warm-start checkpoint (sha `4262b958…` only), the engine/generator sources of the Windows environment and the raw self-play games (45,000) are only referenced by hash. Re-deriving N2 from scratch (or from the warm start) was therefore impossible; GPU (RTX 4070) results also differ bit-wise from CPU runs.
  What *can* still be said: the pack is internally consistent (`nnue_pack.py verify` OK: 913,178 train / 102,869 validation; manifest equals dataset manifest), and the best checkpoint's validation loss in `metrics.jsonl` (0.00178183, epoch 37) is consistent with my integer MSE from the exported file.
- A retraining check of the final step (from the archived best checkpoint's own configuration on CPU) would test determinism across hardware, not N2's strength; it is not planned.

## 4. Consequences (owner's conditional instructions)
N2 is confirmed ⇒ it is the base net for (a) the five S2 heuristics and NMP/RFP/LMR studies (candidates compared directly against the unchanged N2 search on the same net), (b) the teacher for N3 data (`N3-PLAN.md`), both queued behind the remaining PCR measurements; the PCR matches keep the machine busy until they finish.
