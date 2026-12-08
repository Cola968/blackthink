# V0.5 strength programme — plan of record (pre-registration, written 2026-12-08 before any PCR arm is generated)

Branch `claude/nnue-v05-strength` (from `claude/nnue-v05-qat` @ `c0bc11a`). `main`, the accepted V0.4 base (`916d339`) and the V0.4 UCI candidate are not touched.
Elo values are only relative differences between Blackthink builds (one decimal, 95 % CI). No Elo forecast is made anywhere in this document; priorities below are
ranked by *information per CPU hour* and by the *mechanism* they test, not by a predicted gain. A weaker net is never released. Long-term target 3600 CCRL Elo is a goal, not a claim.

Resources: one 4-vCPU cloud VM, CPU only, no paid resources, no GPU process. Node-limited generation is deterministic (CPU contention changes wall time only); SPRTs need the
machine to themselves (time control!). Everything long runs through restart-safe drivers in the background; I look at them sparsely and commit intermediate states.

## 1. Diagnosis of the Elo losses (task 1) — checklist and current evidence
| # | Suspect | Method | Status |
|---|---|---|---|
| 1a | Evaluation scale, sign, perspective, colour symmetry | 1,500 self-play positions of the N1 games (≈ 90 % of them in the training split, so MSE values are optimistic; scale/sign/symmetry are not affected) through the engine (`eval`): corr(net, label) 0.940, corr(classical, label) 0.933, slope label~net 1.09 (classical 1.09), sign agreement 94.2 % (classical 91.8 %), colour-flipped position gives exactly the same value (0 cp difference over 1,500), max \|net\| 2,614 cp, NNUE range ≤ 20,000 < mate bound 31,872 | **no defect** (`docs/test-logs/v0.5/strength/diag_eval_scale.txt`) |
| 1b | NPS handicap of the NNUE evaluation | 4 positions × 4 s: classical 235–740 knps, NNUE 241–703 knps (H=128, AVX2) | **no defect** (depth within ±1) |
| 1c | Mate scores / `EVAL_LIMIT` | NNUE range is clamped to ±20,000, mate bound 31,872; searches prune only on `abs(beta) < VALUE_MATE_BOUND` | no defect by construction; covered by test (see 1e) |
| 1d | Incremental accumulators vs refresh (special moves, null moves) | existing: perft trees (castling, ep, promotions, capture-promotions), random playouts, push_null. **Gap:** nothing checked the accumulator *inside the real search* (qsearch, null-move verification, aspiration re-searches) | regression test added: search with `Evaluator::verify` on (see section 5) |
| 1e | Pruning/reduction heuristics (RFP margin 80·depth, NMP R=3+d/6, LMR, aspiration delta 25) tuned for the classical eval | the classical eval and the net have the same spread (std 481 vs 481 cp), so margins are not off by a scale factor; whether they are *optimal* for a net is an experiment, not an inspection | experiment S (section 4) |
| 1f | Label quality | label = score of a 2,000-node search of the classical engine at sampled plies. The net can at best imitate that search. MSE against the labels: net 0.00591, classical static 0.00741 (net only 20 % better), i.e. the net has mostly re-learned the classical evaluation from ~99 k positions | **main suspect: data volume and label depth, not a code defect**; experiments PCR (data efficiency), D (deeper labels), H (hybrid) |
| 1g | Capacity / regularisation / checkpoint selection | H=128 on 99 k positions overfits (earlier learning curves); `--save-best` selection on the validation split; wd 0.1 / 60 epochs best so far | parameter study only after data volume is raised (a capacity study on 99 k positions would measure the data limit) |
| 1h | Replication of Codex' −9.1 | not reproduced (R1–R3, `QAT-REVIEW.md`) | open; unchanged |

## 2. Priorities (information per CPU hour, mechanism first)
1. **Audit fixes and regression tests** (minutes of CPU): done as listed in section 5.
2. **PCR experiment, B0 and P3 first** (as ordered by the owner). Reason for this order, fixed before any data exists: B0 is the control; P3 spends *more* nodes on every sampled label (4,000 instead of 2,000) and
   pays for it with cheap non-sampled plies, so it tests two things at once at ≈ equal cost — "more positions per budget" and "deeper labels" — which is also the premise of experiment D. P1/P2 (cheap plies only,
   more games) bracket the effect and follow afterwards exactly as in `PCR-PLAN.md`.
3. **Hybrid / residual evaluation (experiment H)**: the net learns `label − classical` and the engine plays `classical + net`. Mechanism: the classical evaluation already carries material and
   piece-square knowledge that a from-scratch net must re-learn from every position; the residual target has a much smaller variance, so the same data should go further. It is cheap (train minutes + one SPRT), uses
   data that already exists (B0) and is therefore interleaved between PCR stages without delaying the owner's sequence (P1/P2 still run after B0/P3 are evaluated).
4. **Deeper labels (D)**, **search adaptation to the net (S)**: section 4, pre-registered before they are run.

## 3. PCR execution (amends `PCR-PLAN.md`; the rest of that plan stands)
- Order: **B0 → P3 → (evaluation of both) → P1 → P2**. Hybrid runs may be slotted between stages (they only read existing data).
- Binary for all generation: `blackthink-datagen-c0bc11a`, built from the clean tree `c0bc11a`, sha256 `4a95fb8a…` (bit-identical to the binary used for the replication; both engine fixes included).
- Parity: `--sample-every 3` (both colours), `--random-plies 8`, hash 16 MB, 1 thread/game; packs de-duplicated on the network key; QC D1–D6 on every pack; opening exclusion with both evaluation opening files merged.
- Budget: nominal nodes of 6,500 B0 games (≈ 1.4e9) per arm; games per arm from a 200-game pilot (`tools/pcr_budget.py`).
- **Measured cost (new):** `nnue_datagen.py` now writes a sidecar `stats/*.json` per game: engine-reported nodes, number of searches and wall seconds, separately for sampled and fast plies; plus wall time of the
  generation run. Caveat stated in advance: `info nodes` is reported at the end of each *completed* iteration, so the nodes of the iteration cut off by the node limit are not counted (real work is higher);
  the wall time is the reliable cost.
- Training recipe (frozen, `PCR-PLAN.md` section 3.4 and `QAT-REVIEW.md`): QAT, H=128, batch 1024, lr 1e-3, λ=0, wd 0.1, 60 epochs, `--save-best`, seed 1 (seeds 2 and 3 for B0 and the best arm afterwards). Q3 v2 for every net.
- Metrics: (1) V_ref MSE (8,000-node labels of 1,500 held-out games, seed 5150001; the engine's own `eval` is used for the net, so the number is the *integer* network), also the classical static eval as reference;
  (2) strength vs seeq at **3+0.03** and at **10+0.1** (SPRT H0 0 / H1 +10, `--min-pairs 30`, ≤ 400 pairs, `balanced_8ply.txt`, 3 concurrent games); (3) each P-arm vs B0 at 3+0.03. Decision rules as in `PCR-PLAN.md` section 4.
- Automation: `tools/pcr_pipeline.py` (stage markers, restart-safe, logs under `docs/test-logs/v0.5/pcr/`).

## 4. Next experiments (task 3) — design, to be frozen with a dated amendment before each is run
- **H — hybrid**: engine option `EvalMode` (`nnue` default | `hybrid` = classical + net); trainer target = label with the classical static evaluation as offset
  (`--residual`: prediction = classical + net output, loss in the sigmoid domain, exporter unchanged). Control = the pure net on the same data. Arms: H0 = pure net on B0 data (already planned), H1 = residual net on the same data.
  Success = V_ref MSE lower **and** SPRT vs seeq better than the pure net's; regression otherwise → documented, not adopted.
- **D — deeper labels**: same positions as B0 re-labelled at 8,000 nodes (the V_ref teacher cost) vs the 2,000-node labels; same recipe. Question: do deeper labels of *the same positions* help, independent of position count.
- **S — search adaptation**: after the best net is known, tune with a pre-registered grid (UCI spin options, default = current values, so nothing changes unless set): RFP margin, NMP reduction, LMR scale, aspiration delta, optionally "no pruning on
  net-uncertain nodes". Each variant vs the same net with defaults at 3+0.03; best variant confirmed on fresh openings and at 10+0.1. Pure measurement; no heuristic is changed in the default build without a confirmed gain.
- **Net capacity / regularisation (G)** only after the data volume is ≥ 300 k positions: H ∈ {64,128,256}, wd ∈ {0.03,0.1,0.3}, early stopping by V_ref rather than by the arm's own validation split.
- Everything above is CPU-only and uses the same SPRT protocol; nothing is called an improvement without a CI above 0.

### Amendment 1 (2026-12-08, before any residual net was trained): H1 definition
- Data: the B0 pack (same positions, same split as the B0 net). Recipe: identical to B0 (QAT, H=128, batch 1024, lr 1e-3, λ=0, wd 0.1, 60 epochs, seed 1, `--save-best`) plus `--residual`; plain-float residual reference run (25 epochs) for Q3-DMG. Engine option `EvalMode=hybrid`.
- Comparisons (all measured, nothing tuned afterwards): (a) V_ref MSE of H1 (hybrid) vs B0 net vs classical static; (b) H1 vs seeq at 3+0.03; (c) H1 vs the B0 net at 3+0.03; (d) H1 vs seeq at 10+0.1 only if the 3+0.03 upper 95 % bound vs seeq is above −15 Elo (rule fixed now to save compute).
- H1 is called **better than the pure net** only if (c) is a PASS or its CI lies above 0. It is called **an improvement over seeq** only if (b) is a PASS or its CI lies above 0 *and* a fresh-opening replication (`balanced_8ply_confirm.txt`) agrees. Otherwise it is documented as a negative or inconclusive result and not adopted.
- The mechanism check (not a strength claim) is V_ref: the residual net must reduce the MSE of the classical static evaluation, otherwise it has learnt nothing the classical evaluation lacks.
- Compute notes: H1 training runs at `nice -n 19` with one thread during the generation of other arms (its wall time is not a reported cost); small builds/tests at nice 19 on the same VM during generation can lengthen generation wall time slightly — periods are noted in the stage log, node counts are unaffected.

### Amendment 2 (2026-12-08, on the owner's new priorities; written while B0 is being trained, no P3 data exists yet)
Owner instruction: finish PCR first; afterwards (1) a native C++ data generator, (2) deeper own search labels, (3) data-efficiency optimisation, (4) prepare scaling to 5 M positions. The owner and Codex run the controlled WDL comparison (PR #16, branch `codex/nnue-wdl-ablation`, base `codex/nnue-v05-windows`; it touches `tools/nnue_wdl_sweep.py`, `tests/test_nnue_wdl_sweep.py`, `docs/V0.5/N2-WDL-ABLATION.md` only): **this programme keeps λ = 0 everywhere and does not vary the WDL share**, so there is no overlap. Codex also works on N2 and the Windows/Lichess integration: nothing of that is touched here.
- Codex' N2 report (1 M positions, +74.1 Elo at 1+0.01 and +100.0 Elo at 10+0.1 vs SEEQ) was relayed by the owner; its data, net, binaries and PGN are not in the repository, so **I have neither verified nor reproduced it** and no number of mine depends on it. If it holds, it supports the hypothesis that data volume is the main lever; it does not change the experiments here, which measure efficiency per CPU hour.
- **Measured before designing the C++ generator** (B0, 6,497 games): total game wall time 7,695 s of which 7,030 s (91.4 %) is inside the engine's search calls; the remaining 8.6 % is Python/python-chess/process start (4 workers on 4 vCPU, a little polluted by niced builds). A native generator therefore cannot raise throughput by more than ≈ 9 % *on this VM*; its value is reproducibility without Python, a single binary for the owner's and Codex' machines, a bit-exact legality/termination check inside the engine, and easy PCR/depth schedules. It is built after PCR, with its own differential test (same games as the Python generator for the same seed, byte for byte, on a fixed set) — that equality is the acceptance gate; no speed claim without a measurement.
- Yield of the pipeline (B0): 239,317 sampled plies → 148,351 rows after the exporter's own filters (check, capture/promotion best move, mate, |cp| > 1000, opening overlap, duplicates) = 62 %, split 133,516 / 14,835. So 1 M filtered rows need ≈ 44 k games (6,497 games give 148 k rows) ≈ 3.7 h of this VM; **5 M rows ≈ 220 k games ≈ 18 h** at 2,000 nodes. Training on CPU at ≈ 70 k rows/s: ≈ 70 min for 60 epochs of 5 M rows. Disk: the game JSONs of B0 take 91 MB (≈ 14 kB/game) → ≈ 3 GB for 220 k games; packs 32 B/row. This is the basis for the scaling plan (section 7), which stays a *preparation* until B0/P3/H1 results exist.
- Order after PCR: (1) native generator (+ differential test), (2) experiment D (deeper labels, parallel thin driver around Codex' `generate_shard`, no second rescorer), (3) data-efficiency measures (position filters, label depth schedule, learning curves), (4) 5 M scaling prepared (automation, QC, budget) and started only after the owner confirms the compute window. Search tuning S and H run in the gaps because they are cheap.

### Amendment 3 (2026-12-08): correction of the generator-overhead estimate; native generator delivered
- **Correction:** amendment 2 estimated that a native generator can gain at most ≈ 9 % because 91 % of the game wall time lies inside the search calls. That inference was wrong: the time measured *around* the UCI search call also contains the UCI round trip, the engine's per-line `info` output and python-chess' parsing of it, which compete for the same 4 vCPU. The direct measurement below replaces the estimate.
- **Native generator** (`src/selfplay_main.cpp` → `bt_selfplay`, driver `tools/nnue_datagen_native.py`): in-process searches, Codex' configuration/RNG/FEN/position_id/validator unchanged (the driver imports `nnue_data`), a game the validator rejects is replayed by the Python generator. Game-over rules mirror python-chess 2.0 `is_game_over(claim_draw=True)`.
- **Acceptance (met):** for the same configuration the game files are byte-identical to the Python generator's: 600 / 600 games (nodes 150, seed 79, 599 native + 1 game that ended inside the random opening, which the driver by design hands to Python; terminations seen: checkmate 371, threefold repetition 224, insufficient material 5 — stalemate and 50-move endings did not occur, so those two rules are only covered by the validator-plus-fallback safety net, not by this test), 60 / 60 (nodes 500 + fast 100), 40 / 40 (nodes 2,000); `tests/test_nnue_datagen_native.py` (ctest `nnue_datagen_native`) repeats a 30-game comparison. The `config.json` files are equal, so either tool resumes the other's directory.
- **Measured speed** (40 games, nodes 2,000, 2 workers each, run while the PCR pipeline kept the machine busy, so only the ratio is meaningful): Python generator 29.7 s, native 18.7 s wall → **1.6×**; at nodes 500 the ratio was ≈ 3.8× (fixed per-game and per-move overhead dominates). Real node counts are available natively (`stats/*.json`, `nodes_are_real`); the Python path's `info nodes` undercounts (it omits the iteration cut off by the node limit), real work per search is ≈ the node cap. Throughput under 4 full workers on an otherwise idle machine will be measured in the first quiet window and reported before any claim is made.
- The PCR arms already generated or running keep using the Python generator (the pre-registered, unchanged procedure); the native generator is used for D, the data-efficiency experiments and the 5 M preparation.

## 5. Defects fixed by the audit (each with a regression test)
See `docs/V0.5/STRENGTH-AUDIT.md` (filled in as items are verified).

## 6. Intermediate backups
Commit + push of `claude/nnue-v05-strength` after every completed stage group (plan, audit, each arm's reports, each SPRT). Large data stays under `/home/user/nnue-data` (not committed; manifests and hashes are).
