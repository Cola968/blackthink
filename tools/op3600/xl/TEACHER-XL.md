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
Known weakness: one learning rate for all; a design that loses narrowly gets one second try with its own rate.

## Stage 2: labels at equal compute
A large net inside a CPU search is slow. Its natural use is the GPU: static labels in very large numbers. Compared at equal time and energy, on Ram's reference set: G3 search 10k nodes | teacher static | mean of both | ensemble.
A static label is expected to be worse per row than a search label; the open question is whether many more positions make up for it.

## Stage 3: transfer
Same playing net, same positions, steps, seeds: (a) search labels, (b) teacher labels, (c) mix, (d) mix plus many extra positions labelled only by the teacher. Then games against G3 with unused openings, then external engines.
