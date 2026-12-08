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

## 5. Defects fixed by the audit (each with a regression test)
See `docs/V0.5/STRENGTH-AUDIT.md` (filled in as items are verified).

## 6. Intermediate backups
Commit + push of `claude/nnue-v05-strength` after every completed stage group (plan, audit, each arm's reports, each SPRT). Large data stays under `/home/user/nnue-data` (not committed; manifests and hashes are).
