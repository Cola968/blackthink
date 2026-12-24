# N3 plan (Claude side) — written 2026-12-08 before any N3 data or net exists

Owner instruction 2026-12-08: finish PCR, give priority to the independent N2 strength confirmation, integrate Codex' N3 pilot,
and (only once N2 is confirmed) use N2 as teacher for N3 with ≈5 M unique positions (≈20 % old / 80 % new), generate on the cloud CPU
(no paid resources), prepare training on the owner's RTX 4070, choose the recipe by controlled ablations, enlarge the net only if an
experiment justifies it, test N3 vs N2 at identical node limits and at 3+0.03 / 10+0.1, then re-test the search heuristics on the
strongest confirmed net. No change to `main`; no parallel timed measurements; no invented Elo; no adoption of unconfirmed candidates.
Coordination: WDL (λ≠0) belongs to Codex (PR #16) — every run here uses λ = 0. A WDL result may later be added as one more
ablation factor by its owner; it is not duplicated here.

## 1. Integration review (branch `claude/n3-integration`)
Merged unchanged: `codex/n3-selfplay-pilot` @ c94b1fb (native `--eval-file`, `nnue_data.py` teacher binding + preflight, restart-safe
native runner, `tools/nnue_mix.py`, tests, 100 pilot games), `codex/nnue-fixednodes-diagnostics` @ 0810d36 (`sprt.py --nodes`, no clock
mode). Not merged: PR #16 (`codex/nnue-wdl-ablation`), because it conflicts with this branch's trainer (residual mode) and the WDL decision is
Codex'. Only its warm-start feature was re-implemented in `tools/nnue_train.py` (`--init-checkpoint`, weights only, fresh optimizer; config key
`init_checkpoint_sha256` as in Codex' trainer; arch/hidden/QAT/residual mismatch refused; test `test_warm_start_transfers_weights_only`).

Verification on this branch (Release build, g++ of this VM, nice'd while PCR generation ran):
- `test_nnue` (C++): all passed; `bench 5` = **55,472** (unchanged V0.4 search).
- `tests/test_nnue_mix.py` 6/6 OK; `tests/test_nnue_teacher_native.py` 2/2 OK **with the real N2 net** (native vs UCI game records equal, corrupt teacher rejected, resume);
  `tests/test_nnue_datagen_native.py` 2/2 OK (classical native == Python records still holds after Codex' changes).
Review notes (none blocking): (a) `nnue_mix` keeps *all* validation rows of both sources, so mixed validation loss mixes teachers — never compare it with
older nets' validation loss; use fixed V_ref sets (§4); (b) mixing excludes only evaluation-opening positions, V_ref positions are separate games;
(c) `nnue_data.py` hashes are bound into generation configs, therefore the PCR runs keep using the frozen checkout `/home/user/bt-nnue` (branch
`claude/nnue-v05-strength`) and N3 generation uses the worktree `/home/user/bt-n3` — never mix them in one run directory; (d) the Python `nnue_datagen.py`
(my stats-sidecar wrapper) does not carry `--eval-file`; N3 generation uses `tools/nnue_datagen_native.py --eval-file`.

## 2. Gates (in this order; nothing downstream starts before its gate)
G0 PCR finished and written up (`PCR-RESULTS.md`). G1 N2 confirmed by my SPRTs (Amendment 5 criterion). G2 data QC D1–D6 + Q3 v2 on every new pack/net.
G3 N3 candidate beats N2 in fixed-node *and* timed play (§6). G4 search heuristics only on the strongest confirmed net.
If G1 fails, N3 data are **not** generated with N2 as teacher; the plan falls back to the classical teacher with the PCR/D results.

## 3. Data (5 M unique positions)
- Old part: Codex' N2 pack (archive 06; `dataset-packed/` + `dataset-filtered/manifest.json`), 913,178 train / 102,869 validation, SEEQ-classical labels at 2000 nodes.
- New part: N2-vs-N2 self-play, native generator `--eval-file n2`, new seed (not 4242001/4242002/2026120803/5150001/7000001..7300001; chosen: **4242003**), 8 random plies, stride 3 (odd, as in N2 data), max 300 plies, Hash 16.
  Node budget / PCR: decided from the PCR result (see §4) and frozen in a dated amendment *before* generation starts.
- Quota arithmetic (Codex): 4.5 M train rows = 0.9 M old + 3.6 M new at 20 %; plus validation (all old 102,869 + ≈10 % of new ≈ 0.4 M) ⇒ ≈ 5.0 M unique
  positions in the mixed pack (train+validation). 25 % old is impossible (needs 1.125 M old train rows > 913,178).
- Volume/time (to be *measured*, not promised): ≈ 4.0 M accepted new rows ≈ 160–180 k games (pilot: 24.4 accepted rows/game at 2000 nodes; B0: 22.8). The pilot
  speed (≈ 355 games/min on 4 workers) is a 100-game figure; first production shard of 5,000 games measures the real rate and the schedule is then stated.
  Cloud VM disk is sufficient (≈ 14 KB/game ⇒ ≈ 2.5 GB). The VM only computes while the session is active (CLOUD-RESTARTS.md): generation is
  chunked/restart-safe and is run while the session stays active.
- Exclusions in the mix: `balanced_8ply.txt`, `balanced_8ply_confirm.txt`, Codex' `n2-fresh-openings.txt` (all evaluation/screening openings).
- QC: D1–D6 (`nnue_dataqc.py`), black fraction, dedup, per-bucket coverage; pack verified by `nnue_pack.py verify`; mix manifest hash recorded.

## 4. Data efficiency decisions from PCR/D (pre-registered rules)
Inputs: B0 (2000/none), P3 (4000/400) [P1, P2 as available] — V_ref MSE, SPRT vs seeq and vs B0, real node/time cost from the stats sidecars; D: labels at
2000/8000/32000 nodes on the same 100k positions, identical recipe.
- PCR: use PCR in N3 generation only if P3 beats B0 at equal nominal budget on V_ref MSE **and** is not worse than B0 in the SPRT vs B0 (the PCR result is on classical
  teacher; with N2 teacher it is assumed transferable — an assumption, stated, not measured).
- Label depth: deeper labels (8000/32000) are used for the N3 data only if the V_ref-MSE gain of the deeper-label net exceeds the gain expected from spending the
  same compute on more 2000-node rows (log-linear extrapolation from the learning curve: Codex' N1 curve 25/50/100 % = 0.00303/0.00245/0.00219 ⇒ −10 % per doubling).
  Otherwise volume at 2000 nodes. The rule is applied mechanically on the numbers in `PCR-RESULTS.md`.

## 5. Recipe ablations (CPU, cloud, sequential, never alongside a timed match)
Base recipe = N2's: warm start from N2 `best_checkpoint.pt`, QAT, H=128, batch 16384, AdamW lr 1e-4 → ×0.01 cosine, wd 0.1, 40 epochs, λ=0, seed 2.
Subset: 1.0 M mixed rows (0.8 M new + 0.2 M old, same split rule), fixed validation. One factor at a time:
(1) warm start vs from scratch; (2) lr {1e-4, 3e-4, 1e-3}; (3) epochs {20, 40, 80}; (4) wd {0, 0.1}; (5) old share {0 %, 20 %, 50 %}; (6) batch {4096, 16384};
(7) hidden {128, 256} **only as a capacity test**: H=256 is adopted only if integer val_score_mse improves ≥ 3 % over the best H=128 arm on the subset *and* an
equal-time test (3+0.03) shows a gain after the NPS cost (a larger net must win in time, not only in nodes); otherwise H=128.
Metrics: integer `val_score_mse` (Q3 v2 exporter path, `tools/nnue_export.py`) on (a) the new-teacher validation split, (b) N2's frozen old validation split; Q3-FID/DMG per Q3 contract v2. Selection by (a); (b) must not degrade by more than 5 %.
Seeds: ≥ 2 seeds for the top 2 arms; arms within seed noise are treated as equal and the cheaper/default recipe wins. Finalists (≤ 2) go to games (§6).
Caution measured on 2026-12-08 (V_ref, 31,545 positions labelled by the classical engine at 8,000 nodes): classical static eval MSE 0.006516, B0 net (148k rows) 0.006247 (−4.1 %),
**N2 (1.0 M rows) 0.006112 (−6.2 %)** — N2 is 2.2 % lower in MSE than B0 but ≈ 140 Elo stronger in play (B0 −46.0 [−72.5,−20.0] vs seeq at 3+0.03, SPRT H0; N2 +96.0 [+60.8,+133.2], different match sets, not pooled).
MSE differences of a few percent therefore say little about strength: val-MSE is used only to discard clearly worse arms; every recipe decision between arms within ±3 % MSE needs games (≥ 3 arms to fixed-node 5000 SPRTs, which are cheap and clock-free).
The winning recipe is frozen in a dated amendment and then run on the full 4.5 M rows on the GPU (§7) — CPU ablation numbers are not strength claims.

## 6. Strength tests of N3 vs N2 (sequential, one timing-sensitive job at a time)
`sprt.py` SPRT H0 0 / H1 +10, α=β=0.05, ≥ 30 pairs, ≤ 400 pairs, concurrency 3, same binary (V0.4 search defaults) with `EvalFile` N3 vs N2:
(i) fixed nodes 2000 and 5000 per move (`--nodes`, separate state files), (ii) 3+0.03, (iii) 10+0.1; openings `balanced_8ply.txt`, replication of any positive result on
`balanced_8ply_confirm.txt`; N3 vs seeq is reported too (relative to the same seeq binary; no adding of Elo numbers from different matches).
N3 is "better" only if both (ii) and (iii) accept H1 or have a lower 95 % bound > 0 at ≥ 100 pairs, and (i) is not negative.

## 7. GPU training preparation (owner's RTX 4070 — nothing is started without the owner's go-ahead)
Deliverables once the pack exists: `docs/V0.5/N3-GPU-RUN.md` with the frozen command (`tools/nnue_train.py --device cuda --owner-approved-gpu --init-checkpoint …`),
pack/checkpoint SHA-256 list, expected steps, verification commands (export parity Q1–Q3 v2, engine load), packed pack parts ≤ 50 MB each via the branch, one GPU process at a time.

## 8. Search heuristics re-test (G4)
HistGravity, ContHist, LmrHist, CorrHist, LmrAdapt and the NMP/RFP/LMR parameter study (Amendment 4), candidate vs unchanged strongest confirmed net, same net on both sides,
SPRT 0/+10, replication on the confirm opening set and 10+0.1 before adoption.
