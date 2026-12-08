# N3 pilot data kit (optional early GPU ablation)

Pilot pack from the first 30,000 contiguous N3 games (N2 teacher, PCR-P3 settings), mixed 20 % old / 80 % new:
train 154,000 old + 616,000 new rows; validation 102,869 old + 65,391 new rows. Data-quality gates D1-D6 pass (`dataqc.md`).
This is a pilot (0.77 M train rows), NOT the final 5 M-row N3 set. Recipes: one-factor grid, epochs are full-scale values
(see `docs/V0.5/N3-GPU-RUN.md`). Nothing here is started without the owner's go-ahead (`--owner-approved-gpu`).
Init checkpoint: `init/n2_best_checkpoint.pt` (SHA-256 7d01900a1006fa772528d4e3db160a233dc79b1f8791ea72d822fd27f4881caf, bound in each recipe).
Join: `python tools/n3_pack_split.py join --parts data/n3-pilot/parts --out <PACK>`.
