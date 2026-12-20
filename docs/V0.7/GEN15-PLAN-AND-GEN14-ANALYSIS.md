# Gen15 plan (A/B/C teacher-depth comparison + separate H768 trial) and Gen14 analysis framework - 2026-12-20/21
Status: PLAN ONLY. No training or self-play is started before the night queue and the 09:20 exclusive benchmarks are finished. Measured and forecast values are marked.

## 1. What is already known about the stagnation (measured)
- Validation loss is flat: Gen13 c0 epochs 1-20 lie between 0.002959 and 0.003003 (best epoch 6: 0.002959), Gen14 c0 between 0.002949 and 0.003009 (epoch 13: 0.002949, epoch 20: 0.002958); epoch-to-epoch noise (~+-0.00002) is as large as any trend. The net stops improving on its own labels after 1-2 epochs at lr 2e-4 when it is initialised from the previous champion. Validation sets differ between generations, so 0.002958 vs 0.002970 is NOT a proof of progress.
- Mirror (different architecture, same data) starts at 0.003309 and reaches 0.002977-0.002981 only after 19-20 epochs: still converging at the end (more epochs or a higher lr might help it; untested).
- Gen14 c0 vs Gen13 c0: -0.4 Elo [-15.8,+15.0], 400 pairs (night queue). Mirror/avg3/avg5 vs c0: +5.2/+11.3/+1.3 with CIs of +-16 (all inconclusive). Details in the morning report.
- History: the Gen9 test of "4x teacher depth at equal node budget" (50k games x 10k nodes, variant 4) failed (H0 for all three candidates) but had only 3.1M rows (vs 11.3M) - confounded, so the question is open.
## 2. Hypotheses to test with data (script `tools/gen14_analysis.py`, read-only, 1 thread, waits until 09:00 and for a cpu_fixed lease)
1. Overlap/diversity: unique position share of Gen14 train vs Gen13/Gen12 train and of Gen14 validation vs Gen13 train; piece-count (phase) histogram; score distribution (median |cp|, share <100, >600); draw share.
2. Label transfer: for positions that occur in both generations, difference of the scores (newer vs older teacher) - small means the teacher family reproduces its own labels (self-consistency, errors propagate).
3. Saturation: loss plateau after epoch 1-2 (measured above) -> more data of the same quality is unlikely to help; label quality (depth) or capacity (H768) should.
4. Mirror vs averages: compare val-loss per epoch with SPRT results once the FINAL jobs have finished; no promotion from validation loss alone.
5. Offline label-quality probe (to run in the Gen15 preparation): 5,000 fixed positions per data arm re-searched at a much higher node count by the same teacher; report mean |label - deep label| per arm and per phase.
## 3. Gen15 comparison design (same teacher = Gen13 c0 for all arms)
| Arm | games x nodes | node budget | expected rows (forecast) | status |
|---|---|---|---|---|
| A | 200,000 x 2,500 | 5.0e8 | ~11.3M train (as Gen14) | **already exists = Gen14 data (teacher Gen13 c0)**; no new self-play needed |
| B | 100,000 x 5,000 | 5.0e8 | ~5.6M | to generate |
| C (optional) | 50,000 x 10,000 | 5.0e8 | ~2.8M | to generate; only if B shows a gradient |
Equal node budget does not mean equal wall time (deeper searches have lower NPS because of cache/TT growth, and per-game overhead differs): record games/s, CPU-seconds and nodes per arm from the first 2,000 games and report real effort.
Training conditions identical except data: recipe c0 (QAT, lr 2e-4, lambda 0, init Gen13 c0 best checkpoint, seed 6, batch 16384, H512 arch 2, same older-pack pool). Because rows differ 2-4x, run two controls: (i) equal epochs (20), (ii) equal optimizer steps (more epochs on the smaller packs, ~45,000 steps like Gen14). Plus (iii) an equal-rows control: A sub-sampled to B's row count (same random seed), to separate "fewer rows" from "better labels". Evaluate every candidate against Gen13 c0 (fixed 25k nodes, SPRT [0,+5], independent openings) and the best arms head-to-head. A difference between arms below ~10 Elo needs several thousand pairs; no claim from smaller samples.
Order (after benchmarks): B self-play first (if the GPU/CPU windows allow; day only, <=12 workers under leases), analysis of A (Gen14 data) in parallel. Night rule applies: <=4 CPU threads 22:20-09:00, no GPU training at night.
## 4. Separate H768 trial (not mixed with the data comparison)
Facts: the engine format allows MAX_HIDDEN = 512 (`src/nnue.hpp`), so an H768 net cannot be loaded by 0.6.0/N7; it needs engine changes (limit, accumulator buffers, AVX2 loops/Q3 export) and a new net version. Accumulator work scales with hidden size: a slower NPS is expected (forecast ~20-35%, MUST be measured). Training from scratch lost heavily in earlier tests (H256 from scratch about -120 Elo vs H512 chain), so use a function-preserving widening of Gen13 c0 (new neurons with zero outgoing weights) and train on the existing Gen14 pack first (no new self-play). Evaluation must include a time-control match, because fixed-node tests hide the NPS cost. Stage: prototype branch only, nothing merged.
## 5. Risks
Equal-node-budget comparisons are sensitive to the teacher (the same teacher family produces the labels); a null result would again point to capacity/architecture rather than data. Any win must be confirmed with unused openings before promotion; Gen13 c0 stays champion until then.
