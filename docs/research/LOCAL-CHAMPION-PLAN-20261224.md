# Local champion experiment (prepared 2026-12-24, not run). RESEARCH_ONLY

Tool: `tools/local_champion_ab.py` (dry-run in the cloud with a stand-in net; never run with the real champion files).

## Order on the owner's PC
1. `tools/holdout_recheck.py` over all arm packs; the tool refuses to run unless the report says PASS.
2. Arms, identical batch, epochs, learning rate, seeds, initial weights (`avg3.pt`):
   - `A-old`: a set of positions with their old labels.
   - `B-40k`: the same positions, same order, 40k-node labels (checked byte-wise by the tool).
   - `C-new`: B plus new data, with the recipe that wins the cloud tests (Ram's old/new mix, epoch results).
3. Each arm against the unchanged champion: 800 pairs at 25k nodes and at 10+0.1.
4. `KEEP_CHAMPION` unless the 95 % interval is above zero in both. A candidate then needs confirmation with fresh
   openings and a new seed; promotion is the owner's decision.

No rollback step is needed: champion files are only read (hashes checked before and after), nothing is installed.

## Open before running
- Which positions form A/B (Ram's same-position 40k sets are the natural choice) and their local holdout check.
- Learning rate 5e-5 and 4 epochs are a starting proposal, not measured: the champion was trained with lr 2e-4,
  20 epochs from a13c0. Run a short lr pilot (2e-5 / 5e-5 / 1e-4) on arm B first.
- 25k nodes / 10+0.1 cost about ten times my cloud matches; reduce pairs if the PC time is short.
