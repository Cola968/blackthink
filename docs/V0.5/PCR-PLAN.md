# PCR and data-efficiency experiment — preparation (nothing generated or trained yet)

Written 2026-12-08, before any arm was generated. **Interpretation note:** "PCR" is not defined anywhere in the repository. This plan reads it as
**playout-cap randomisation** (KataGo): most plies of a self-play game are searched with a small budget (cheap moves, diverse positions), and only the
positions that become training samples are searched with the full budget (good labels). If the owner meant something else, only section 1 changes; the
infrastructure (sections 2, 3, 5) is generic.

## 1. Question and arms
Does spending the same search budget differently give a better net per unit of compute? All arms use the same engine binary, the same openings logic
(8 random plies, seed-disjoint games), `--sample-every 3` (both colours, `N1-RESULTS.md`), hash 16 MB, 1 thread per game, and the sampled plies are the same
deterministic stride positions, so the existing exporter / validator / packer apply unchanged.

| arm | sampled plies (label + move) | other plies (move only) | nominal cost per game vs B0 (expected) |
|---|---|---|---|
| **B0** baseline | 2000 nodes | 2000 nodes | 1.00 |
| **P1** | 2000 | 200 | ≈ 0.40 |
| **P2** | 2000 | 500 | ≈ 0.50 |
| **P3** (better labels at ~equal cost) | 4000 | 400 | ≈ 0.80 |

Mechanism: `fast_nodes` (optional config key; absent = old behaviour and old config hash) — `tools/nnue_data.py generate` / `tools/nnue_datagen.py --fast-nodes N`;
unit test `test_playout_cap_randomisation_caps` checks the cap of every ply. Randomising *which* plies are sampled (KataGo's coin flip) would need the exporter/validator
to accept non-stride samples (Codex's `validate_game` requires the stride); not done — deterministic stride keeps the whole pipeline verified. Hard prerequisite: the engine
binary must contain the node-limit fix (depth 1 always completes; otherwise a 200-node cap would regularly return no score) and the UCI flush fix.

## 2. Equal-cost accounting (fixed before generation)
- Cost unit 1: **nominal search nodes** = Σ over searched plies of the requested cap (`tools/pcr_budget.py`; searches normally stop at the cap — measured: B0-like run `n1-run3`
  1.41e9 nominal nodes vs. 1,403 s × 4 workers ≈ 1.7e9 real nodes).
- Cost unit 2: **wall time** of generation on this VM with 4 workers and nothing else running (reported per arm, not used for matching).
- Budget: the nominal nodes of 6,500 B0 games (≈ 1.4e9 ≈ 23 min). Each arm gets `floor(budget / mean nominal nodes per game)` games, the mean taken from a 200-game pilot of the arm
  (so P1 gets roughly 2.5× the games of B0). Positions per arm are then whatever the filters leave; reported, not matched.

## 3. Evaluation (all fixed now)
1. **Reference validation set V_ref** (primary quality metric, identical for all arms): 1,500 games with seed 5150001 (disjoint from every training seed), exported with the same filters, then every
   position re-labelled at **8,000 nodes** with the same engine via `tools/nnue_rescore.py` (Codex, teacher = own engine). Metric = `val_score_mse` of each arm's net against these labels
   (`tools/nnue_evalval.py`-style MSE of `sigmoid(cp/400)`), integer network (QAT forward = integer network). No arm's own validation split is used for the comparison.
2. **Learning curve** per arm at 25 / 50 / 100 % of its training rows (`--train-shard-limit`), and the same curve against nominal nodes.
3. **Strength:** each PCR arm's final net vs the B0 net, `tools/sprt.py`, 3+0.03, `--min-pairs 30`, H0 0 / H1 +10, ≤ 400 pairs, `balanced_8ply.txt` (and a fresh-opening replication
   `balanced_8ply_confirm.txt` if the first run is not a clear loss). All arms also vs seeq in the same way (context only).
4. Training recipe: identical for every arm, chosen **before** generation from the replication (`QAT-REVIEW.md` section 4): the best-playing net there was QAT, wd 0.1, 60 epochs (−53.9 vs seeq; plain float −121.7, but that run also differed in wd/epochs, so QAT alone is not proven; the clean ablation `qat_wd0_ep25` vs `float_ref` is run first, see section 7). Default recipe: QAT, H = 128, batch 1024, AdamW lr 1e-3, λ = 0, wd 0.1, 60 epochs,
   `--save-best`, seed 1, and the same recipe again with seeds 2 and 3 for B0 and the best PCR arm (seed noise is not measured anywhere yet; one seed per arm would not support a claim).
5. Q3 contract v2 (`Q3-CONTRACT.md`) for every exported net; D1-D6 (`tools/nnue_dataqc.py`) for every pack (network-key de-duplicated, both colours).

## 4. Decision rules
- **PCR is called data-efficient** only if, at equal nominal budget, (a) V_ref MSE of the arm is at least 5 % lower than B0 averaged over 3 seeds **and** (b) the SPRT of the arm vs B0 is a PASS or its
  95 % CI lies above 0. (a) alone supports a mechanism ("labels/positions are better"), not a strength claim.
- A regression (SPRT H0 accepted, or CI entirely below 0) is reported as such and ends the use of that arm; no arm is retuned after seeing strength results.
- Everything is reported, including arms that fail; nothing is adopted into any branch by this experiment.

## 5. Procedure (commands; CPU only — no GPU process is needed for ≤ 1 M positions at H = 128)
```
BIN=<engine with both fixes; sha256 recorded in the arm's config.json>
# pilot (cost per game), then the arm
python tools/nnue_datagen.py --engine $BIN --source-commit <40-hex> --out data/P1 --games 200 --workers 4 --seed 7100001 --nodes 2000 --fast-nodes 200
python tools/pcr_budget.py data/P1 --budget-nodes 1.41e9          # games_for_budget
python tools/nnue_datagen.py ... --games <games_for_budget> ...    # resumes the pilot games
python tools/nnue_data.py export --source data/P1 --out data/P1-set --shards 8 --validation-percent 10 --exclude-openings <opening file>
python tools/nnue_pack.py pack --dataset data/P1-set --out data/P1-pack           # network-key de-duplication on by default
python tools/nnue_dataqc.py --pack data/P1-pack --out reports/P1-dataqc --repo .
python tools/nnue_train.py --pack data/P1-pack --out runs/P1-s1 --hidden 128 --epochs 60 --batch 1024 --lr 0.001 --weight-decay 0.1 --wdl-lambda 0 --qat --save-best --seed 1
python tools/nnue_export.py --run runs/P1-s1 --checkpoint best.pt --pack data/P1-pack --out nets/P1-s1.bnn --report reports/P1-s1.json --engine $BIN --float-reference-mse <B0 float reference>
```
Seeds: B0 7000001, P1 7100001, P2 7200001, P3 7300001, V_ref 5150001 (all different from N1's 4242001). One generation process uses all 4 workers; never run two arms, a training and an SPRT
at the same time on the same machine (timing). Wall-clock estimate on this VM: generation ≈ 25 min per arm (equal budget), training ≈ 1-3 min per run, V_ref labelling ≈ 5 min, each SPRT ≈ 10-60 min.

## 6. Known limits / risks (stated in advance)
- Fast plies make the games weaker; samples are taken at positions reached by weak play. P1 (200 nodes) is the extreme; P2/P3 bracket it.
- Node caps are an upper bound of the real work; PCR arms with many short searches have slightly higher per-node overhead (UCI round trip), so wall-time cost may be higher than the nominal ratio.
- Labels are still 2000-4000-node scores of the classical evaluation: the ceiling of imitation. A net trained on better labels (teacher rescoring) is a separate experiment.
- The N1 results so far (`N1-RESULTS.md`, `QAT-REVIEW.md`) show that validation loss does not by itself predict strength; hence the SPRT is the gate, V_ref only supports a mechanism.

## 7. Status before the first arm
- Prepared and tested: `fast_nodes` mechanism, `nnue_datagen.py --fast-nodes`, `tools/pcr_budget.py`, unit test `test_playout_cap_randomisation_caps` (passes with the real engine).
- Open precondition (cheap): play the clean QAT-vs-PTQ ablation (`qat_wd0_ep25` vs seeq, same protocol as R1/R2) so that the recipe above is justified; the recipe is then frozen. Not started: pilot games, V_ref generation, any arm.
- Needs the owner's go (generation ≈ 25 min per arm of CPU on this VM; no GPU, no cost).
