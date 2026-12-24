# Local champion experiment (prepared 2026-12-24, not run). RESEARCH_ONLY

Tool: `tools/local_champion_ab.py` (dry-run in the cloud with a stand-in net; never run with the real champion files).

## Order on the owner's PC (follows BT-MAXA2-EPOCH-TRANSFER-20261224)
1. Check hashes of AVG3 net and checkpoint, the MAX-A2 build and options, the original recipe and the protected tests.
2. `tools/holdout_recheck.py` over all arm packs; the tool refuses to run unless the report says PASS.
3. Arms: `B-old` / `C-40k` hold the same positions in the same order, only the labels differ (name them `A-old`/`B-40k`
   on the command line, which triggers the byte-wise check). The unchanged champion is the reference.
4. Per arm and seed (two): one 16-epoch warm start from `avg3.pt`, checkpoints at 4, 8, 16 on the common LR schedule.
   The candidate epoch is chosen on validation loss only, then frozen.
5. Primary: candidate vs champion, 1000 pairs fixed in advance, 10+0.1, 1 thread, 64 MB, fresh openings (`--openings`),
   no early stop. Supplementary: fixed nodes, and epoch 16 vs epoch 4 per arm.
6. Failures: an engine crash, illegal move or time forfeit is reported; a run with such events in either engine is
   invalid until explained. Unfinished (capped) games are reported and bounded conservatively.
7. `KEEP_CHAMPION` unless the paired 95 % interval is above zero. No promotion without the owner.

No rollback step is needed: champion files are only read (hashes checked before and after), nothing is installed.

## Arms requested for the next champion generation (one change at a time)
| arm | data | initial weights | isolates |
|---|---|---|---|
| reference | - | unchanged MAX-A2 | |
| A-old | more data with original-type labels | AVG3 | continuation itself |
| B-40k | the same positions, 40k labels | AVG3 | label depth |
| C-diverse | many games, few rows per game, few epochs | AVG3 | diversity and less repetition (compare with A-old at equal rows) |
| D-pre | large pretraining, then the 40k set: `--arm-init D-pre=pretrained.pt` | pretrained | two-stage recipe (compare with B-40k) |
| E-cold | as B-40k: `--arm-init E-cold=none` | random | value of the warm start (needs its own lr, ~1e-3) |

A cold arm should not share `--lr` with the warm arms; run it as a second invocation with `--lr 1e-3`.

## Open before running
- Which positions form A/B (Ram's same-position 40k sets are the natural choice) and their local holdout check.
- Learning rate 5e-5 and 16 epochs are a starting proposal, not measured: the champion was trained with lr 2e-4,
  20 epochs from a13c0. Run a short lr pilot (2e-5 / 5e-5 / 1e-4) on arm B first.
- 25k nodes / 10+0.1 cost about ten times my cloud matches; reduce pairs if the PC time is short.
