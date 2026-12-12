# N5 targeted relabelling plan (candidate C variant) and repeatable improvement cycle — 2026-12-12

Status: PLAN + selector tool only. Nothing here was started against the running campaign. Candidate B (Codex, `build/n5/recovery/training/B`) is untouched.
Own data only: the d2clean-v1 self-play pack, own engine, own search scores. No foreign engine labels, no hold-out positions, no position-specific rule.

## 1. QA findings on the running candidate B (read-only, 2026-12-12 18:20–18:35)

| Item | Finding |
|---|---|
| Recipe | `nnue_train.py` BT-A2 hidden 256, bucket_scheme 1, SCReLU, QAT, `--wdl-lambda 0.15`, lr 3e-5 -> 3e-6 (cosine, ratio 0.1), wd 0.1, batch 8192, 2 epochs = 5,494 steps, seed 2, pack d2clean-v1 (manifest 479e428c…). |
| Warm start | `init.pt` sha256 5bd67ee5… = `n5-experiments/wdl-ablation/runs/wdl-15/best.pt` (pinned in `tools/n5_prepare_nnue.py`). Bucket scheme 1 on both sides, accepted by the T04a check (the run started). Model weights only, fresh optimizer. |
| Device | **CPU.** `config.json: device_type=cpu`, command line `--device cpu --threads 4`, no `--owner-approved-gpu`. RTX 4070 at the time: 7 % util, 9 W, 210 MHz (idle; 1.7 GB used by desktop apps). Not a defect: the GPU needs the owner's flag and Codex did not copy it. |
| Throughput | 100 steps per ~26.5 s = 3.7 steps/s ≈ 31k rows/s. Whole run ≈ 1,480 s (~25 min) plus 2 validation passes. Earlier GPU runs of the same trainer: wdl-15 46 steps/s, armD-l15 29 steps/s (8–12x faster). On the GPU B would take roughly 2–4 min (estimate). |
| LR / loss | LR follows the cosine exactly (step 700: 2.89e-5 as computed). Train loss 0.0039 -> 0.0036–0.0038 after 2,700 steps (noisy, 100-step windows). **Not comparable with wdl-15 (val 0.004357)**: B's labels are N3@4000 on 22.5M rows, wdl-15's were N4@40k on 2.04M rows. |
| Validation | Game-level overlap train/val: **0** (1,025,845 / 114,295 games). Network-identity overlap train/val 0 per dataqc; my 24-byte key ignoring the side to move found 10,789 shared piece layouts (0.05 %), which differ in side to move — not a leak under the pack's own identity definition. |
| WDL perspective | Whole train split: wdl bytes 7,678,138 / 7,164,008 / 7,658,012, no 255. Mean score by result for the side to move: loss −248, draw +6.7, win +259. Mean score white-to-move +67.7, black-to-move −57.9. Sign agreement (decisive result, |score| >= 300): 0.978. Byte 26 vs raw game result on a 12,000-row sample of d2clean train: 0 mismatches, 0 unknown (11,921 games). |
| Score scale | Teacher scores are clamped to −1000..+1000 (min/max exactly ±1000; |cp| > 1000: 0.0 %), std 358, mean |cp| 251. Relabelled rows must obey the same range or the label scale of the two teachers differs in the tails (Arm D rule: drop mates and |cp| > 1000, count them). |

### Corrections / risks to hand to Codex

1. **`--save-best` selects by validation loss against N3 labels.** For B this is harmless (same teacher). For C (10 % rows relabelled by N5@40k, validation frozen N3) a better student on the N5 labels can have a *worse* validation loss, so save-best would pick the epoch closest to N3. Use the last checkpoint for C, or add a small frozen validation subset (e.g. 100k validation rows, never trained on) relabelled by the same N5 teacher and judge on both.
2. **Label scale check before training C.** On the 50 % representative slice, compare N5@40k labels with the stored N3@4000 labels (slope, MAE, sign flips). The static eval-scale check showed wdl-15 spreads evaluations ~5 % wider than B1; a systematic offset between the 10 % and the 90 % would be learnt as a position-independent bias. Accept slope 0.9–1.1 or rescale explicitly and document it.
3. **In-place replacement does not raise the weight of hard positions.** Relabelling 2.25 M rows improves label quality there, but the category frequencies in training stay unchanged. If relabelled rows should count more, build the training pack as relabelled 2.25 M + a proportional 6.75 M of N3 rows (25 % share instead of 10 %) — see recipe R2.
4. **Run the Arm D relabel gates for C too** (teacher engine/net sha256, `EvalFile loaded`, `EvalMode nnue`, `Threads 1`, 40000 nodes, parity of 100 existing labels, resume manifest with discarded-mate log). `tools/n5_arm_d_relabel.py` already implements them; the pack stage there rewrites whole packs, so a thin adapter is needed for in-place label replacement.
5. Counts behind the category shares are small (19 gross misses at 25k: quiet defence 8, conversion 7, king 3, draw defence 1, tactics 0). Treat the shares as a hypothesis; one case moves the rate by 0.2 points.

## 2. Targeted selection for the approved 2.25 M N5-40k labels

Original recipe C (`tools/n5_prepare_nnue.py`): 10 % of train labels replaced, stratified by phase, side, result and material. **Deviation (candidate C-targeted, if C has not started yet):**

| Share | Rows | Category | General rule (computed from occupancy, pieces, side to move, stored score/result) |
|---|---|---|---|
| 50 % | 1,125,000 | REP representative | everything not in a targeted category, drawn proportionally by phase x side x result x material (= the original recipe) |
| 20 % | 450,000 | QUIET quiet defence / opponent threats | side to move equal or worse by own search (−350..+20 cp), >= 8 non-pawn pieces; stage 2 keeps positions with no winning capture for the mover and an opponent null-move threat (capture of a more valuable or undefended piece, mate threat) |
| 15 % | 337,500 | CONVERT conversion and material trade-offs | side to move better by search (+150..+700) or material (>= +2) with >= 4 non-pawn pieces; or search and material disagree by >= 80 cp; or unequal rook count at equal material |
| 10 % | 225,000 | KING king safety | middlegame with a queen; king danger of either side in the top decile (enemy piece weight within distance 3 + missing pawn shield + open file; threshold measured on shard 0) |
| 5 % | 112,500 | DRAW draw defence, difficult endgames | <= 6 non-pawn pieces and (not better and drawn, or clearly worse and not lost) |

The targeted 50 % follows the recovery-position miss shares (quiet 8, conversion 7, king 3, draw 1) with floors of 5 % — the owner's quotas are what this rule gives (21 / 18 / 8 / 3 before floors).

Rules: single category per row (order DRAW, KING, CONVERT, QUIET, REP); inside a category weight 2 for "hard" rows (stored score and game result disagree: score >= +150 and loss, <= −150 and win, |score| <= 60 and decisive), weight 1 otherwise; pool = quota x reserve (REP 1.12, QUIET 1.25, CONVERT 1.5, KING 1.2, DRAW 1.2) because mates and |cp| > 1000 are dropped after relabelling (Arm D: 10.5 % dropped on a random sample; winning positions will lose more — an estimate, to be measured on the first 50k labels); train split only; one row per network identity; exact exclusion of every hold-out position by key (`tests/data/n5_recovery_504.csv`, `n5-critical.txt`, blunder database, Lichess regression, opening books); output order interleaved so that any prefix is a stratified sample and the relabel can stop at any time.

Tool: `tools/n5_select_relabel.py PACK OUT --budget 2250000 --exclude-fen …` (read-only on the pack, no engine, never touches validation files). Selection manifest: `selection.npz` (shard, row, category) + `selection-report.json`.

Diversity: positions are replaced in place, so the position set, phase and bucket histograms are unchanged by construction; the report lists the category counts and the side-to-move balance (D6 limit) of the pool.

## 3. Cost of the relabel

* Codex pilot (N5 teacher, 40k nodes, 1 thread): 61.57 positions/s -> 4.51 h per million -> **10.15 CPU-hours** for 2.25 M positions.
* Real wall time with 12 workers on the 8-core/16-thread Ryzen 7 5700X: measured Arm D rates today 267–276 positions/s (loaded) and 421 positions/s (night run with N4) -> **1.5–2.3 h** (estimate; the 12 workers do not scale linearly because of SMT). With 16 workers and no other load expect the upper end of throughput, not more than ~1.3x.
* 8000-node labels would be 5.5x cheaper but the pilot shows 126/192 same moves and 20/191 gaps >= 150 cp against 147/192 and 5/191 at 40k; the 40k rows are the right choice for the targeted categories.

## 4. Repeatable improvement cycle

1. **Measure** categories: fixed-node (25k) gross misses on the development set (504 positions) **and** a second, fresh set that is never used to design selection (new positions from other calibration games; proxies for category only, no labels from them). Record the categories, counts, and one-sided intervals.
2. **Select** own positions with `n5_select_relabel.py`; quotas = clamp(0.5 x share of misses, 5 %, 25 %) for the four targeted categories, representative >= 50 %.
3. **Relabel** with the frozen teacher at 40k nodes under the Arm D gates (hashes, parity, discarded-mate log, resume manifest, checksum-validated output).
4. **Train** from the current best checkpoint, low LR, QAT, fixed seed; export with the Q3 gate; check eval scale against the predecessor (slope 0.9–1.1).
5. **Accept only on confirmed improvement:** regression suite, blunder-database gate, endgame/tablebase check, fixed-node category counts on both sets (no category worse than the predecessor beyond noise), then a 3+0.03 SPRT against the current best (H0 0 / H1 +6, 600 pairs, no concurrent load) — H1 required. Otherwise reject, keep the predecessor, record the negative result.
6. One change per cycle; every cycle records selector report, teacher hashes, pack manifest, training config, export JSON and test logs.

## 5. Alternative recipes if B or C show no strength gain

* R1 **B without gain:** the recipe moves labels back to the weaker N3@4000 teacher. Fall back to wdl-15 and use C-targeted.
* R2 **C-targeted, 25 % relabelled share:** relabelled 2.25 M + proportional 6.75 M N3 rows (9 M rows, ~1,100 steps/epoch at batch 8192), 3–4 epochs from wdl-15.
* R3 **lambda step:** wdl-25 vs wdl-15 at 3+0.03 (wdl-25 beat wdl-00 by +76 fixed-node; eval scale +8.5 %); cheapest new arm, one SPRT.
* R4 **Arm D from wdl-15:** B1-teacher labels (371k rows) with lambda 0.15 started from wdl-15 instead of B1; armD-l15 started from B1 and was never tested against wdl-15.
* R5 **Self-distillation of hard positions:** label positions where wdl-15 evaluation differs from its own 40k search by >= 150 cp (found by a CPU scan, own data only).
* Not recommended without new evidence: more epochs on the existing 2.04M pack (wdl-15 validation loss flat 0.004359 -> 0.004357 in the last two epochs), H512 (prior negative), A3 from scratch on small packs (−87 Elo).

## 6. Using the hardware without disturbing time-based tests

* CPU relabel (12 workers) and any 3+0.03 SPRT must never overlap; node-limited jobs (blunder regression, 25k-node recovery positions, fixed-node SPRTs) are insensitive to CPU load and may share the machine.
* GPU training (owner approval needed per run) uses ~1 core for the loader; do it between SPRT blocks, not during. Training B-sized runs on the GPU takes minutes instead of ~25 min.
* Unmeasured: how much a 4-core background job biases a timed test. Before relying on overlap, run one A/A (same binary on both sides) with and without background load and compare Elo/NPS.

## 7. Selector self-test (shard 0 only, budget 50,000, 18:35, below-normal priority, < 1 min)

* 704,469 train rows read, 0 validation files read, 515 hold-out keys loaded (504 recovery positions, blunder database, Lichess regression); 2,000 stored rows round-trip through FEN -> `pack_fen` with 0 key mismatches, so the exclusion keys match the pack identity. No hold-out position occurs in shard 0 (expected: they come from calibration games, not self-play).
* Eligible rows in shard 0: DRAW 77,154 (11 %), KING 31,873 (4.5 %), CONVERT 148,293 (21 %), QUIET 174,690 (25 %), REP 272,459 (39 %); king-danger threshold 7. All pools can be filled (pool 3,000 / 6,000 / 11,250 / 12,500 / 28,002 for quotas 2,500 / 5,000 / 7,500 / 10,000 / 25,000).
* Side to move: 0.50 black in every targeted pool (first version had 0.376 in CONVERT, fixed by drawing half per side), REP 0.491.
* Not yet done: full 22.5 M scan (expected a few minutes single-threaded), stage 2 (python-chess quiet/threat filter), measured drop rate after relabelling, label-scale check.
