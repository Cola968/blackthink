# PC return / offline research tools — 2026-12-27

**RESEARCH_ONLY.** Private branch. No runner activation, network/engine default changes, holdout admission, external data transfer, training, or rating claim. These tools are separate from the current engine and do not replace existing gates. Inputs are explicitly supplied local files, no scan of the owner's drive.

## 1. NNUE: quantify float movement that fails to reach the export grid

`nnue_grid_diagnostics.py` complements the existing `grid_delta_audit.py` (which compares deployed BNN integers) and `BT-A-010/checkpoint_preflight.py` (loader/export correctness). It inspects actual float-master checkpoints and separates zero movement, subgrid drift and integer change by tensor and by king/output bucket. QA=255, QB=64 and ties-to-even in float64 match the inspected trainer/exporter. Refuses unsupported virtual-feature states, incompatible dimensions/config and nonfinite values.

On the PC, substitute the exact **known** hashes for the start and milestone checkpoints; trusted local artifacts only:

```sh
python nnue_grid_diagnostics.py start.pt milestone.pt --base-sha256 BASE_HASH --candidate-sha256 CANDIDATE_HASH
```

Compare against the actual BNN payloads and existing Q3 tests. If no output weight crosses the grid, distinguish no float update from subgrid motion, then check gradient/optimizer logs and schedule. Do not select a new LR from these values in isolation. If the historical E096 raw checkpoints are unavailable, record BLOCKED; never reconstruct their float state from BNN. CLI requires PyTorch (not installed in current execution environment); NumPy core tested synthetically.

## 2. Data: stream verification of paired depth arms

`btd_pair_audit.py` extends the existing in-memory matched-pair check to on-disk files, chunked, with SHA receipt, strict sorted and unique original uint64 IDs, equal non-score bytes, and valid STM/WDL values. Separately invoke for each split.

```sh
python btd_pair_audit.py a.btd b.btd a_original_ids.npy b_original_ids.npy source_manifest.json --source-manifest-sha MANIFEST_HASH
```

Original IDs must be mapped and verified by upstream provenance/replay checks; a shared manifest pin alone does not establish that mapping. BTDATA1 does not contain castling/EP/clock/history. Do not use this tool as a holdout or full legality admission. No synthetic source IDs for existing datasets. Existing full cross-global and sealed local checks still apply.

## 3. Measurement

`k1_measurement.py` is a plan generator and **offline** analysis prototype for the MESSPROTOKOLL-V2 concept. It creates 1,000 opening/opponent cells, with 250 opening IDs, four opponents per opening, exactly 100 openings/opponent, both colors, two crossed subjects = 4,000 games (2,000 each). All 210 subsets of four opponents are covered once; four distinct rotation orbits add 40 cells, preserving exact opponent balance and reducing pair overlap imbalance. Seed 12 synthetic fixture: 33–34 shared openings per opponent pair. Use actual independently checked opening IDs and their frozen file hash.

```sh
python k1_measurement.py plan opening_ids.txt --sha256 OPENINGS_HASH --seed 12 > plan.json
python k1_measurement.py analyze plan.json results.csv --plan-sha256 PLAN_HASH --bootstrap 2000 --seed 28
```

Result CSV columns: opening_id,opponent,subject,color,points,termination. Subjects blackthink/control; color white/black; points 0/0.5/1 from subject perspective; termination normal/subject_forfeit/opponent_forfeit. Infrastructure-invalid pairs must be resolved separately per preregistration before analysis; no dropping engine forfeits. All 4,000 unique game rows are mandatory. The analysis emits fixed-rating logistic score estimates, opening-cluster 97.5% bootstrap intervals, per-opponent pentanomial, leave-one-opponent-out sensitivity and low-vs-high rating-gap difference. Opponent rating uncertainties and two-way clustering remain missing; access to verified binaries, source opening disjointness and actual game logs remain required. No official CCRL score.

## Tests

```sh
python -m unittest -v test_nnue_grid_diagnostics test_btd_pair_audit test_k1_measurement
```

Executed in cloud Python 3.12.16 / NumPy 2.3.5: 18/18 synthetic unit tests passed (5 NNUE, 7 data, 6 measurement). No new engine games, real dataset audit or training occurred in this tool suite. No new research hypothesis admitted. The user's existing local CPU/GPU order and safety settings are authoritative.
