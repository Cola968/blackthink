# Blackthink — External Data Pilot
Owner authorization 2026-12-28 20:13 CET. Separate branch from immutable MAX-A2 source `39f631be163c849088ffe4aa9b77fdf59b7fd0fe`. Research only. No Main/Champion promotion, third-party weights/source import, public release, or local CPU/GPU usage. Operation 3600 untouched. All new data and outputs isolated. Budget 0€.

## P0 — initial live inventory
- Dot Cloud shell at 20:14 CET: nproc=9 (visible logical allocation, not measured dedicated sustained cores), 9.7 GiB total RAM/7.1 GiB available, workspace 20 GiB/19 GiB available, no nvidia-smi, NumPy/zstandard/pyarrow present; Python chess and torch absent. No stress benchmark or competing heavy job.
- Kaggle account settings at 20:13 CET: 0:00/30h GPU allotment used, 0:00/20h TPU, private datasets 719.1 MB/214.75 GB, private models 0 B/214.75 GB. Existing draft session off; T4 x2 selectable, no allocation started. Existing GPU quota is real; runtime CPU/RAM/VRAM not remeasured. Historical 4 CPU/29 GiB RAM/2 Tesla T4 (16 GB each) is not a new allocation. No private code/data transfer, no new account or spending.
- Codespaces/CircleCI/Datalore/Deepnote live/terms audit in progress; no reliance on historical quotas without verification.

## P1 — initial release gate
Lichess official grouped JSONL https://database.lichess.org/#evals (CC0) is first candidate; grouped highest-depth evaluation first PV, White perspective documented https://raw.githubusercontent.com/lichess-org/api/master/doc/specs/schemas/CloudEval.yaml ; normalize only after explicit STM and score scale verification. FEN4 lacks history; do not treat as legal full-path Teacher equivalence. Retain origin, license, snapshot/hash and depth/knodes, exclude mates and illegal/unstable rows. HF flattened mirror loses explicit PV order; profiling only unless equivalence verified. LC0 ODbL/DbCL and public produced-work obligations HOLD; Stockfish NNUE data-specific license/provenance HOLD. No foreign weights or source imported.

## P2 — active
Independent data pipeline under tools/external_data_pilot/; test fixtures / tiny public sample only, not admitted to any existing dataset. Full exact canonical keys and independently complete global protected set verification required before actual pack admission, not merely a local duplicate count.

## P3-P4 — DO NOT LAUNCH until actual gate passes
Current A4s8 E7 H768 weight referenced by local campaign SHA prefix aa9a4245… but actual BNN and float/EMA checkpoint are not accessible on verified GitHub route. Current exclusion manifest is also missing: 341,372 reported keys incl all 600 sealed + variants are not independently available; cloud 4.6M pool was disqualified. Continue data pipeline. No guessing/reconstruction or replacement of checkpoint, no training or Elo claims. No interference with current local Opus campaign.
A vs C first; same verified float start, exact architecture, fixed budget, matched class/phase bins and seeds, predeclared common validation; B/D and fine-tuning only after meaningful A/C. No loss-only promotion. Fixed-node and timed paired games only after full gate and available zero-cost capacity. Preserve all raw WDL/penta/timeouts/paired CI; final independent holdout remains separate.

This status is updated only on this private branch. No paid resources used; no runtime launched.
