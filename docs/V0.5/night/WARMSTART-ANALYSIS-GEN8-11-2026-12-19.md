# Why did Gen10 a10w succeed while the other variants failed? (analysis of existing runs, 2026-12-19)

Local relative results; hypotheses are marked as such. Source: gen2-run/auto/state.json, results.jsonl, tools/n6_gen2_auto.py recipes.

## Facts per candidate (init = starting checkpoint, lam = WDL blend; lam 0.0 = pure search-score target)
| Gen | Cand | init | lam | epochs/lr | val_loss_last | Outcome (fixed 25k nodes unless noted) |
|---|---|---|---|---|---|---|
| 8 (teacher A6F, variant 3: 200k g x 2.5k n, prev 4) | a8 | p16 | 0.25 | 20 / 2e-4 | 0.00943 | provisional promote (STC +1.2 vs a6f) |
| | a8w | champion | 0.25 | 20 / 2e-4 | 0.00939 | H0 |
| | **a8f** | p16 | **0.0** | 20 / 2e-4 | 0.00287 | **promoted (full)** = A8F |
| 9 (teacher A8F, variant 4: only 50k g x 10k n, prev 1) | a9 / a9w / a9f | p16 / champion / p16 | .25/.25/0 | 12 / 3e-4 | .00910/.00867/.00344 | all H0 (-125/-36/-64) |
| 10 (teacher A8F, variant 3: 200k g x 2.5k n, prev 4) | a10 | p16 | 0.25 | 20 / 2e-4 | 0.00930 | H0 -46.6 |
| | **a10w** | champion | **0.0** | 20 / 2e-4 | 0.00287 | **+73.5 [+41.3,+106.9] fixed; STC3+.03 +22.6; 10+0.1 +23.2** |
| | a10f | p16 | 0.0 | 20 / 2e-4 | 0.00292 | H0 -19.0 [-40.2,+2.1] |
| 11 (teacher A10W, variant 1: 200k g x 2.5k n, prev 3) | a11 | p16 | 0.25 | 16 / 3e-4 | 0.00951 | H0 -74.4 |
| | a11w | champion | 0.0 | 16 / 3e-4 | 0.00289 | pending (trained 10:30, not yet evaluated) |
(val_loss of lam=0 vs lam=.25 runs is NOT comparable: different targets.)

## What the pattern says (and does not say)
1. **Both successes (a8f, a10w) used lam = 0.0** (search score only); all lam=0.25 candidates that were evaluated against a champion failed (a8w, a9, a9w, a10, a11) except a8 (provisional only). Lam=0 alone is not sufficient: a9f, a10f (lam 0 from p16) failed.
2. **Warm start from the champion with lam=0** is the best-performing combination so far (a10w +73.5 fixed-node), but n=1: a9w (champion warm, lam .25, only 50k games) failed, a8w (champion warm, lam .25) failed. The only evidence for "warm start works" is a10w; the evidence is confounded with lam=0 (a10w is the only warm lam-0 run before a11w).
3. **Data volume/shape matters as a confounder:** Gen9 used 50k games x 10k nodes (variant 4) and every candidate failed; Gen8/10/11 used 200k x 2.5k. The Gen9 failure is therefore not evidence about warm start.
4. **p16 as common base is a fixed point:** the p16-init candidates (a, f) restart from the same old base net every generation, so they have to reproduce the whole lineage's progress from one generation of data (11-37M rows). The champion-init candidate inherits the cumulative training. As the champion improves while p16 stays fixed, the p16 variants get relatively worse (a10 -46.6 -> a11 -74.4 with unchanged recipe class).
5. a10w trained with a different data-mix: prev 4 packs pooled (37M rows) vs prev 3 in Gen11.

## Hypotheses (unproven)
- H-A: score-only target + champion init is what gains Elo; the WDL blend (lam .25) dilutes the search-score signal because games between the champion and itself carry noisy results.
- H-B: p16-based variants cannot win once the champion is far from p16; they waste ~1 GPU hour each per generation.
- H-C: more pooled generations (prev 4, 37M rows) help.

## Consequences / plan (recipe adaptation, no blind repetition)
- Drop the p16-init variants (a, f) from generations >= 12 unless a11w fails (keep a11f running as already queued; a11 is already rejected -74).
- For Gen12 run three CHAMPION-init variants that differ in ONE factor each vs the a10w recipe (lam 0, lr 2e-4 at 20 epochs, prev 4): (i) lr 1e-4, (ii) prev 4 vs prev 2 data pool (isolates H-C), (iii) lam 0.1 (isolates H-A). Evaluate sequentially; this is a controlled ablation instead of three different p16 shots.
- Report a11w result as the replication of a10w (second warm lam-0 run): if a11w also passes, H-A/B gain credibility.
- Orchestrator code change (recipes for k >= 12) will be made at the next safe restart (no change to the running process); drafted, not applied.

## Addendum 2026-12-19 12:45 (owner points 1, 2, 4)
- **a11w STC 3+0.03 is potentially CONTAMINATED:** it ran 12:14-~12:40 while my Correction-History fixed-node queue (6 concurrent games, queue4) loaded the CPU (a timing-sensitive test must run exclusively). Its result (+5.4 [-21.4,+32.3] at 160 pairs when read) is NOT used for any decision. A11W (if provisionally promoted by the orchestrator, which only needs fixed-node H1 + no STC rejection) is NOT a confirmed champion: the confirmation must be repeated under exclusive conditions (10+0.1, 300 pairs, A11W vs A10W). Fixed-node results are load independent and stay valid.
- **Gen12 design (controlled ablation, all four from the champion checkpoint, same data pool unless the factor is the pool, same seed 6, same epochs/steps):**
  - C0 control: unchanged a10w recipe (warm champion, lam 0.0, lr 2e-4, 20 epochs, prev 4 pooled gens).
  - V1: lr 1e-4 (only lr differs).
  - V2: prev 2 (only data pool differs; epochs adjusted to keep the step budget equal, documented).
  - V3: lam 0.1 (only lam differs).
  Interpretation: each variant is compared with C0 (same-champion control), not only with the champion; differences between C0 and champion-vs-variants isolate the factor. Single seed: effects below ~15 Elo are not resolvable.
- **p16 variants (a, f):** evidence across Gen9-11: 0 successes of 6 evaluated p16 candidates since Gen8 (a9 -125, a9f -64, a10 -46.6, a10f -19.0, a11 -74.4), the only success a8f when the champion was still near p16. Policy: remove p16 candidates from the regular production chain from Gen12 on; keep a p16 score-only control only every 4th generation (Gen16, Gen20, ...) or when a warm-start candidate fails twice in a row (to detect a drifting lineage).
