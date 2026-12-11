# Opening coverage and outcome-label audit, 2026-12-11

The opening replay result at 793123ef is a warning, not proof of a single
root cause. Published `codex/n4-supervisor-repair` source already implements
a deterministic random opening prefix and `nnue_train.py` uses
`lambda*WDL + (1-lambda)*sigmoid(score/scale)` for known results. Unknown
results use search scores exclusively. The trainer default lambda is 0.25;
older N4 boost recipes explicitly specify 0.0. The actual N4b/N5 run config
and outcome coverage must be checked, not inferred from defaults.

## New read-only tool
`tools/n4_opening_data_audit.py` uses the raw source config, export manifest,
raw game hashes and optional hash-bound BTDATA1 pack. Counts first moves,
first pairs and four-ply prefixes separately for generated games, retained
games and retained rows, by train/validation. Reports Shannon entropy,
frequency and outcome coverage. Compares every packed WDL byte with the
source game's result in the correct side-to-move perspective. Rejects
unknown game IDs, split overlap, corrupted shards, mismatched source config
and manifest, and wrong trainer pack hash. Uses chunked NumPy reads with
bounded working memory (per-game arrays, no per-position objects). Exact
move-order categories are not ECO or transposition-aware opening families.
The report does not replace full D1-D6 or legality checks.

PowerShell, with actual original source paths:

```powershell
python tools/n4_opening_data_audit.py --raw <raw-game-directory> --export <original-export-directory> --pack <D2-clean-pack> --training-config <training/config.json> --out opening-coverage.json
python -m unittest discover -s tests -p test_n4_opening_data_audit.py
```

If a merged/reindexed pack does not bind to one source manifest, the tool
rejects it instead of silently assigning opening families to the wrong game.
Use the raw/individual export without --pack for a raw coverage audit; obtain
an explicit verified mapping before analysing merged rows. Trainer config must
match the exact pack manifest; config is not checkpoint attestation. The
full-pack weight is not reported for a shard-limited training run.

Nine synthetic regression tests pass. No production pack or actual trainer
config was available on this machine; no production opening frequency or
WDL coverage is claimed. No live or training changes, no foreign labels.

## Controlled quality experiment after audit
1. Freeze same net/init, seed, split, sample order, optimiser, epochs, teacher
   and own position pack. Measure current lambda and known-result fraction.
2. Compare lambda=0, 0.15, 0.25 first if current run used 0; otherwise include
   the current value and one alternate. Use same search engine and match
   conditions, and independent whole-game holdout with opening-position
   leakage excluded. Compare fixed nodes and fixed wall time; do not compare
   raw training losses across different target definitions.
3. Separately test an opening-balanced own generation pilot, not mixed with
   the lambda change. Audit generated game vs retained rows; keep game and
   position split separation. Move-order diversity alone is not strength.
4. A licensed book may be a separate reversible live configuration test,
   never a substitute for raw-engine strength calibration. Preserve a
   human slot and finish active games before any change.
5. Do not use the Lichess replay examples as both training material and
   independent holdout; no external engine evals used as targets.
