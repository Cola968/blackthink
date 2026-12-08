# Independent review of Codex' N1 report (`codex/nnue-v05-windows` @ `7fa4b14`) and integration

Written 2026-12-08 on `claude/nnue-v05-qat` (merge `4bdcf78` of `7fa4b14` into `claude/nnue-v05` `7c49816`). `main` untouched.
All Elo values are relative differences between Blackthink builds (3+0.03, paired openings, one decimal, 95 % CI); nothing here is an absolute rating.

## 1. What I verified independently (read code + tests, not only the report)
| Item | Result |
|---|---|
| QAT = straight-through fake quantisation of `ft.weight`, `b0` (QA), `w1` (QB), `b1` (QA²·QB) | matches `nnue_export.quantise` grids; confirmed |
| Windows fixes, merged | no conflict with the Linux build; Linux ctest unchanged by them (section 6) |
| D2 "0 leaks to 3,179 evaluation opening positions" | **cannot be confirmed from the report alone**: the check uses the same key as the exporter (tautology, 2.2) |
| Net/SPRT artefacts (`n1-v0.5-h128-qat.bnn`, PGN, state) | **local to Codex' machine, not in the repository**: not reproducible from the repository |
| SEEQ reference | the planned binary hash `8e54ebef…` was not found; a rebuild from `8b3ed66` (`6d6aadb3…`) was used, Hash 128 (plan: 16). The −9.1 is against *that* binary |

## 2. Defects found (all fixed on this branch with tests; negative findings kept)
1. **Q3 measures the wrong thing for a QAT net.** `float_vs_quantised` of a QAT net compares the *grid* forward with the integer forward, so it only shows the final integer truncation: `mean 0.4994 cp, max 0.9999 cp` is exactly the signature of a uniform error in [0,1) cp. "Q3 passed" is therefore no statement about quantisation quality. Fix: Q3 contract v2 (`Q3-CONTRACT.md`): Q3-FID (export-grid forward vs integer), Q3-PTQ (plain float vs integer, non-QAT only), Q3-DMG (integer `val_score_mse` ≤ 1.05 × plain-float reference). Fixed *before* measuring any QAT net.
2. **QAT rounding in float32** (`torch.round(x*scale)`) while the exporter rounds in float64 (`rint`, ties to even): near-ties can differ by one grid step. Fix: float64 decision in `BTNet.grid_params()`; tests assert that the integers used by the forward equal `nnue_export.quantise` (mutation "b1 on QA·QB grid" and "float32 rounding" are both caught — the first one initially survived and led to the identity assertions).
3. **The QAT test used a fresh net** (weights ≈ 0.08, never near the clamp), so it could not detect clamp/saturation errors. `test_qat_fidelity_saturated_net` uses large weights and many saturated hidden units.
4. **No range enforcement during QAT**: exporter overflow bounds (`|b0q|+40·max|W0q| ≤ 32767`, `|W1q| ≤ 128`) are checked only at export. Unchanged (the exporter rejects a violating net); documented.
5. **Selected checkpoint ("step 1332") not reproducible**: selection code was not in the repository. Added `--save-best` (writes `best.pt`), `--checkpoint` for export/eval.

### 2.2 D1–D5 corrections
- D5 (duplicates) and the D2 leak audit use the **same position key as the exporter**, so they cannot disagree with it. `tools/nnue_dataqc_codex.py` is Codex' audit, kept verbatim; `tools/nnue_dataqc.py` now counts duplicates on the **network key** (occupancy + piece nibbles + side to move, no castling/ep/clock), also across train/validation (leak) and against the evaluation openings.
- Pack-level dedup on the network key (`nnue_pack.py --dedup network`, manifest `dedup`, `dropped.network_duplicate`; `verify` checks the claim). On `n1-pack4` (the N1 data) it dropped only **5** positions (`dropped.network_duplicate`): the duplicate problem is small in this data set, the real defect was that the check could not have seen them.
- D6 (new): side-to-move balance of the sampled positions (`stm_black_fraction`).
- Codex' `--exclude-openings` takes a single file; the evaluation opening set is two files (`balanced_8ply.txt`, `balanced_8ply_confirm.txt`). Both must be given (QC now accepts several).

## 3. Sampling parity (the owner asked for this explicitly)
Cause: 8 random opening plies + `--sample-every 4` ⇒ every sampled ply has the same parity ⇒ **only white-to-move positions** (N1 data: D6 black fraction 0.0). The net is colour-symmetric (perspective features), so this does not bias the evaluation, but it halves the position variety and breaks the intended stm balance.
Fix: `nnue_datagen.py` refuses an even `--sample-every` unless `--allow-single-colour`; default is now 3.
Demonstration (24 games, seed 99, 2,000 nodes, `--sample-every` default 3, 912 positions): white-to-move 463, black-to-move 449, **black fraction 0.492** (`docs/test-logs/v0.5/qat-gates/parity_demo.txt`).

## 4. Replication on identical data (my own run; **not a clean QAT-vs-PTQ ablation**)
Data `n1-pack4` (network-key dedup, 99k training positions, seed 4242001; even-stride data of the original run, the parity fix is not applied retroactively), H=128, batch 1024, lr 1e-3, λ=0, seed 1, `--save-best`. Engine with both engine fixes (node limit, UCI race); reference `bins/blackthink-seeq` (`8e54ebef…`, the planned hash), 3+0.03, 3 games parallel, paired openings, SPRT H0 0 / H1 +10, `--min-pairs 30`.

The two nets differ in **more than QAT** (this is a confound, stated up front):
| Run | Net | Training | Result vs seeq |
|---|---|---|---|
| R1 | `ptq-best.bnn` = `float_ref_best` | plain float, wd 0, 25 epochs, best checkpoint, then PTQ | **−121.7** [−168.4, −78.8], H0 accepted at pair 104 |
| R3 | `qat-wd0-ep25-best.bnn` = `qat_wd0_ep25_best` | QAT, wd 0, 25 epochs (= R1 recipe + `--qat`), best checkpoint | **−83.1** [−119.4, −48.5], H0 accepted at pair 130 (final 132 pairs −81.8 [−117.5, −47.7]) |
| R2 | `qat-best.bnn` = `qat_wd0.1_best` | QAT, **wd 0.1, 60 epochs**, best checkpoint | **−53.9** [−82.4, −26.1], H0 accepted at pair 208 (final 210 pairs −52.5 [−80.8, −24.9]) |
All three with 0 forfeits (`docs/test-logs/v0.5/replication/`, manifests `docs/V0.5/n1/sprt_manifest_replication.json` and `..._r3.json`). R3 (added afterwards, same protocol, played after R1/R2 because the confound was noticed) is the clean ablation: same recipe as R1 except `--qat`. Order of play: R1, R2, R3; no run was repeated or discarded.

Q3 (contract v2, validation split 10,758 positions, plain-float reference MSE 0.002273):
| Net | Q3-FID mean / max cp | Q3-PTQ mean / max cp (reported) | integer val_score_mse | Q3-DMG ratio |
|---|---|---|---|---|
| float_ref_best (R1) | 0.497 / 1.000 | 7.69 / 40.06 | 0.002299 | 1.011 |
| qat_wd0.1_best (R2) | 0.502 / 1.000 | 7.43 / 40.35 | 0.002252 | 0.991 |
| qat_wd0_ep25_best (R3) | 0.500 / 1.001 | 9.45 / 44.44 | 0.002293 | 1.009 |
(Q3-FID max 1.0001 cp is ≤ the 1.1 cp threshold; PTQ gate 5/60 cp: the plain-float nets fail the *mean* 5 cp gate, as already in N1: that is why the gate only binds non-QAT nets and why Q3-DMG exists.)

Findings (what the data supports, and what it does not):
- Quantisation damage in validation MSE is small (+1.1 % for PTQ), yet R2 is ≈ 68 Elo better than R1 (−53.9 vs −121.7; the CIs overlap only in their tails). **Validation MSE does not predict strength at this resolution** (0.002299 vs 0.002252 is a 2 % difference).
- Clean ablation R3 vs R1 (only `--qat` differs): −81.8 vs −121.7, i.e. ≈ +40 Elo for QAT, but the two 95 % CIs overlap broadly (R1 [−168.4, −78.8], R3 [−117.5, −47.7]; no paired test between the two runs was made, each is vs seeq): **QAT helps in the point estimate, the effect is not established as significant at these sample sizes.** The further ≈ +28 of R2 over R3 (wd 0.1 / 60 epochs) is likewise within the CIs. "QAT is needed" stays a well-motivated hypothesis (integer net = what is played; PTQ error 7-9 cp mean), not a measured certainty.
- Even the better net is clearly *below* seeq (−52 … −54), far from Codex' −9.1. **Codex' number is not reproduced.** Possible reasons, none verified: 152k vs 99k positions, different SEEQ binary, Hash 128 vs 16, GPU vs CPU training, different checkpoint selection. Codex' own run was inconclusive at 400 pairs (no decision), so it supports neither "N1 is on par" nor a release.
- Consequence: N1-class nets stay not adopted; nothing is integrated into V0.4. No scaling to 1 M positions: the pre-registered rule needs a quality that neither run reaches.

## 5. Numbers are local
Q3 reports for the nets are in `/home/user/nnue-data/qat-train/*.report.json` (local to the cloud VM, not committed; the two played nets are committed as `nets/n1-replication/*.bnn`).

## 6. Gates on this branch (`docs/test-logs/v0.5/qat-gates/`)
- `tests/test_nnue_train.py` with `BT_ENGINE` set: 15 passed, 1 skipped (engine cross-check on random nets needs `BT_GENNET`, not built here; that comparison is part of the ctest `nnue` target).
- `tools/run_tests.sh`: ctest Release 7/7, ASan+UBSan 7/7, TSan `test_uci` clean, `bench 5` = 55472 (unchanged classical search).

## 7. Open
- Codex' artefacts (GPU run, net, PGN) cannot be inspected; a reproducible re-run needs the exact net, PGN and state to be committed or described by hash (a request for Codex, `CODEX-COORDINATION.md`).
- The UCI race fix is available separately as a V0.4 candidate (`docs/V0.4/UCI-FLUSH-FIX-CANDIDATE.md`, branch `claude/v04-uci-flush-fix`).
- PCR / data-efficiency experiment: prepared, not run (`PCR-PLAN.md`).
