# Operation Teacher XL (owner's order 31.12.2026, runs now, G4 has priority)
Goal: a teacher whose evaluation quality is not limited by the speed of the playing engine; its knowledge then goes to a compact playing net.
Own data and own labels only, random start, no foreign weights, 0 EUR, protected rows excluded, strength claims only from controlled games. This replaces the earlier note "after the campaign".

## Stage 1: pilots (rules fixed before any result)
Same rows (pack-g3, 53 M), same row order, 12,000 steps x 16,384, same learning rate, float weights. `xl.py`, `chain.py`, `plan.json`.
| run | design |
|---|---|
| ctl768 | structure of the playing net thr12 (control; second seed = size of chance) |
| w1024, w1536, w2048 | wider (w1536 second seed) |
| deep768 | deeper: 64 instead of 16 units, three residual blocks |
| atk768 | attacks by square of the attacked piece AND of the attacker, full width |
| graph | pieces are nodes, attacks are edges, five rounds of message passing |
| tform | pieces are tokens, four attention layers that see attacks and square distances |
| ctl768-res15 | control with 15 % game results in the target |
Reported per run: error against the search score, share of errors > 0.25 expected points, log loss against game results (only rows with a valid result), training time, video memory, labels per second. Afterwards also the mean of several nets (ensemble).
Exam 1: validation rows of pack-g3 (separated by game). Exam 2: fresh rows of the night 30./31.12. (24,000 nodes), protected and duplicate rows removed; no net here has seen them. Exam 3: Ram's reference set.
A design goes on only if it beats ctl768 on exam 2 by more than the gap between the two seeds, both in error and in log loss, or in log loss alone. Better error with equal log loss = it only copies G3 better.
**Changed 31.12. 08:44, before any result (independent review by Ram):** about 82 % of the "results" in our old rows are adjudicated from our own evaluation and cannot be told apart per row. Their log loss therefore decides nothing and is reported for information only. New rule for stage 1: a design goes on to stage 2 if its error on exam 2 beats ctl768 by more than the gap between the two seeds. This shows only that it copies the search labels better. Whether it knows more is decided on games really played to the end (Ram's reference set) and by matches. Without that set no design is called better. Interval corrected: resamples without a valid row are left out (they counted as error 0).
Known weakness: one learning rate for all; a design that loses narrowly gets one second try with its own rate.

## Stage 2: labels at equal compute
A large net inside a CPU search is slow. Its natural use is the GPU: static labels in very large numbers. Compared at equal time and energy, on Ram's reference set: G3 search 10k nodes | teacher static | mean of both | ensemble.
A static label is expected to be worse per row than a search label; the open question is whether many more positions make up for it.

## Stage 3: transfer
Same playing net, same positions, steps, seeds: (a) search labels, (b) teacher labels, (c) mix, (d) mix plus many extra positions labelled only by the teacher. Then games against G3 with unused openings, then external engines.

## The eight designs in numbers (counted 31.12., not measured; `cost.py`, 4,096 real positions, mean 19.1 men and 24.9 attacks)
| design | weights | weights in memory | with gradient, optimiser, average | video memory for a training step, expected | operations per position | against control |
|---|---|---|---|---|---|---|
| ctl768 | 7.19 M | 27 MB | 137 MB | 2.4 GB | 138 k | 1.0 |
| w1024 | 8.99 M | 34 MB | 171 MB | 2.5 GB | 181 k | 1.3 |
| w1536 | 12.59 M | 48 MB | 240 MB | 2.7 GB | 266 k | 1.9 |
| w2048 | 16.20 M | 62 MB | 309 MB | 2.6 GB (2 parts) | 351 k | 2.5 |
| deep768 | 7.69 M | 29 MB | 147 MB | 2.5 GB | 646 k | 4.7 |
| atk768 | 19.57 M | 75 MB | 373 MB | 2.5 GB (2 parts) | 205 k | 1.5 |
| graph | 1.73 M | 7 MB | 33 MB | 7 GB (4 parts) | 25,100 k | 182 |
| tform | 1.25 M | 5 MB | 24 MB | 7 GB (4 parts) | 34,200 k | 248 |
Video memory = rows (1.9 GB incl. order) + weights + values kept for the backward step (counted on the CPU in 32 bit). Real numbers come from the 200-step probes. Operations = multiply-adds and row additions for a full evaluation without the shortcuts of the playing engine.
The pilot with 15 % game results is parked until the result lock is lifted (`WDL-AUDIT.md`).

## Same conditions here and on Kaggle (31.12. 09:56, before any pilot result; owner approved Kaggle for graph and tform)
- **One training file for all ten pilots:** xl/pack/t00.btd, 52,120,125 rows = the old rows of pack-g3 after the full check with Ram's union (pack-g3 itself still held about 1.7 % protected or duplicate rows and is not used any more). Result byte unknown, game id 0. SHA-256 in xl/pack/manifest.json. The unfinished ctl768 on pack-g3 (step 10,000) is dropped and starts again.
- Same program, 12,000 steps x 16,384, lr 1e-3, seed 1, result share 0. Different GPU types round differently; that is far smaller than the gap between two seeds.
- **Exam only here:** Ram returns teacher.pt; all ten nets are judged by the same program on the same validation rows of pack-g4 (xl/exam2.json). Validation, sealed and test rows are never uploaded.
- Local: ctl768, w1536, deep768, atk768, w1024, w2048 and the two second seeds. Kaggle: graph, tform (xl/remote-runs.json). If nothing has started there by 14:47, both go back into the local queue.

## Kaggle not used (31.12. 11:25)
Terms of Use of 22.06.2025, section 9: licence for all submissions "in each case to enable us to operate the Services", "royalty-free, perpetual, irrevocable, and worldwide". Privacy policy of 05.02.2024 lists uploaded notebooks and datasets among the collected information and names "Develop New Services" as a purpose. No sentence excludes AI training. The owner's condition (strictly necessary service only) is not met, so nothing was uploaded. graph and tform run locally after the fast pilots (job 701, plan-late.json), about 7 h, in BF16 like all others.

## Pilots, 31.12. 12:15 (12,000 steps, same rows, 524,850 exam rows; error against our own search scores x 1000; no Elo)
| net | error | tail |
|---|---|---|
| deep768 | 4.537 | 9.237 |
| w2048 | 4.540 | 9.092 |
| w1536 (two seeds) | 4.550 / 4.565 | 9.018 / 9.105 |
| w1024 | 4.560 | 9.033 |
| ctl768 (two seeds) | 4.573 / 4.571 | 9.142 / 8.991 |
| atk768 | 4.676 | 9.408 |
Reading: the best is only 0.8 % better than the control; two seeds of the same net differ by up to 0.3 %. Width alone does not make a teacher. atk768 is worse at this length. Ensemble and graph/transformer decide the rest (check 14:47).

## Comparison with the student (31.12. 13:30, 20,000 unseen rows)
G4-D 3.99, G4-A 4.06, thr11 4.37; best single teacher w1536 4.57, mean of six 4.24. After 12,000 steps from scratch the teachers are weaker than the student they should teach. A pilot ranks designs, it does not make a teacher. Next step is therefore a long run of the best design (with the attack inputs and the training length of the student), not distillation.

## Check 2 (31.12. 14:55)
graph: error 4.645, tail 9.233 (6,182 s of training, ten times the control) = worse than ctl768 (4.573 / 4.571). tform: step 2,500 of 12,000, end about 19:00. By the fixed rule graph and atk768 are out. deep768, w2048, w1536 and w1024 pass formally (their gain is above the seed gap of the control, 0.002), but the gain is at most 0.8 %, and the two w1536 seeds differ by 0.015. No design is called better knowledge: Ram's reference set is not there yet.
Means of several nets incl. graph on all 524,850 rows: job 650-xl-exam (exam_all.py). No distillation: the pilots are weaker than G4-D.

### Means of several nets (15:03, 524,850 rows; interval against ctl768)
| | error | against ctl768 |
|---|---|---|
| all nine | 4.098 | -0.475 [-0.495, -0.455] |
| one per design (seven) | 4.101 | -0.472 |
| eight without graph | 4.139 | -0.434 |
| ctl768 + graph | 4.272 | -0.301 |
| two seeds of ctl768 | 4.353 | -0.221 [-0.235, -0.207] |
| best single net (deep768) | 4.537 | -0.037 [-0.062, -0.011] |
The mean helps ten times more than any design. graph is weak alone but most different (error correlation 0.854 against 0.89-0.91) and therefore useful in a mean. Seven designs are as good as nine nets.
Still not better than the student: G4-D had 3.99 on the 20,000-row sample (other rows, not directly comparable). A mean copies the search labels better; that it knows more is not shown.
**Decision on the long teacher run:** none today. GPU order: curriculum, then tform to its end. A long run would be too late for the final match of this campaign. If one is made later: a small team of two or three different designs with the training length of the student, not one bigger net. Ram's reference set decides first.
Fault found: chain.py did not queue itself again after giving way (os.replace stood behind a comment sign). Fixed 15:15, tform queued again from step 3,000; no work lost.
