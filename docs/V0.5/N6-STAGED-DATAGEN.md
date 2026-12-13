# N6: staged generation and candidate adaptive node allocation

Parent `chatgpt/n6-lazy-nnue` @ `3b98a7c14f178cb57ae817fd084cab0e00f6deb7`.
Experimental separate branch; do not interrupt a running campaign or change its teacher/history policy. No release approval, no production process launched.

## Exact paths: use these first

1. `tools/n6_stage_jobs.py`: assign verified training jobs to 2–32 deterministic hash stages, streaming via buffered files; preserve original IDs and full FENs. Identical full FENs go to the same stage. Every stage is independently hashed, ordered by ID and suitable for resume. Stage proportions are random-like, **not** exact quotas; check source/category composition and train/validation separation before packing. Input is either ID TAB FEN (fixed-node path) or ID TAB tier TAB FEN (adaptive path). Never include holdout/validation. 791 generated fixture rows preserved exactly, deterministic manifests.
2. `n6_label_blocks.py --max-blocks N`: immutable prefix of one input; extend later with larger N or 0 for whole input. Reports `prefix-*.json` rather than false completion. Fixed-node results and selection IDs remain unchanged; downstream pack builder must consume precisely the completed selection IDs and use matching WDL/provenance. Tested 8 -> 12 -> 16 rows, only missing blocks computed, first block hash identical.
3. `label-batch ... fresh-sparse` / `n6_label_blocks.py --policy fresh-sparse`: reset only TT slots written during the previous position. Ordinary fresh and retained policies unchanged; cannot share sparse TT across Lazy SMP workers. Exact 600 pairwise label output comparisons on 100 FENs at each hash size (score, move, depth, nodes). 240,000 store/probe comparisons; collision, clear, resize and sharing refusal passed.
   - 16 MiB hash: 0.961x in short Linux ABBA benchmark (do not select it blindly).
   - 128 MiB hash: 1.249x vs ordinary **128 MiB** fresh; does not show advantage over 16 MiB.
   - Actual production retained-hash policy is different; do not switch it for these gains.

At 500 labels/s, 25M labels still require 13.89h. Ten stages mean first 2.5M can be available in about 1.39h, not that 25M labels finish in 1.39h. Reuse the already available pinned 2.25M native labels instead of regenerating. Train/evaluate each useful milestone; stop scaling if independent strength and quality plateau. Preserve game-level train/validation split. User host runs sequential heavy jobs; no time match during labeling/training.

Example commands (after confirming exclusive CPU, same teacher and train-only source):
```
python tools/n6_stage_jobs.py --input jobs.tsv --out stages --stages 10 --train-only-confirmed
python tools/n6_label_blocks.py --input stages/stage-00.tsv --out labels/stage-00 --engine ENGINE --net NET --workers 12 --hash 16 --nodes 40000 --execute --exclusive-cpu-confirmed
```
Run stage 01 only when needed. For exact 40k generation use the two-field input. Typed input is for the adaptive pilot below. Native Windows benchmark still required.

## Adaptive experimental path: blocked pending validation

One root iteration observer records the first candidate after a completed iteration, without changing ordinary search. Shadow mode continues the same search up to 40k and obtains independent deep target. No duplicate shallow search/restart. Hard rows always use full 40k (all targeted defence, conversion, king pressure, endgames). Easy rows only for representative positions. Root check, forced moves, small endgames, near rule-50 and tactical unstable positions protected.
- strict: >=6k nodes, <=20k, depth >=8, three stable best moves, <=30 cp range, quiet nonchecking move.
- balanced: >=4k nodes, <=16k, depth >=6, two stable best moves, <=50 cp range; captures only with nonnegative SEE, nonchecking and nonpromotion. No claim that these rules detect every threat.
- Uniform reservoir shadow pilot per pinned teacher/net/input/hash/profile. No silent mixing with 40k labels. Gate: >=600 early cases, zero >=150 cp or mate discrepancies, Wilson upper <=1%, early MAE <=25 cp, projected speedup >=1.20x with audit overhead. Score divergence is a proxy, not a proven tactical blunder.
- Matching successful pilot required by supervisor. 5% deterministic online full-depth audit, halt/quarantine at a catastrophic score discrepancy or audit MAE regression, >=20 early audit cases required for completion. Immutable block receipts store actual search budget and early diagnostic columns. Never overwrite original labels. Independent time-SPRT and blunder suite still required after training. No holdout data used for policy fitting/training.

Technical sample only: 40 generated games from old trained BT-A1 H512 (NOT WDL15, NOT N6-A0/B0), 791 FENs. Two non-overlapping 320-row subsets tested. All 640 shadow/full fixed labels exact to parent; actual early labels exactly matched shadow probe.
| Profile | Early rows | >=150 cp or mate discrepancy | MAE early | Projected speedup including audits | Actual early vs shadow |
|---|---:|---:|---:|---:|---:|
| strict | 14/320 | 0 | 8.36 | 1.026x | 0.924x |
| balanced | 130/320 | 2 | 13.91 | 1.432x | 1.520x |

Both profiles FAIL the gate. Balanced is faster but has risk; do not select it now. A real pinned teacher pilot is needed on verified representative training input; if both fail, retain full 40k. A 50-row CLI smoke confirmed the unsuccessful gate refuses production before creating output.

```
python tools/n6_adaptive_labels.py pilot --engine ENGINE --net NET --input typed-training-jobs.tsv --gate pilot.json --profile balanced --pilot-rows 5000 --workers 12 --execute --exclusive-cpu-confirmed --train-only-confirmed
```
Only successful pilot allows identical config to invoke `run` with `--out`.
Outputs are quarantined 10-column TSV, not canonical pack; do not use in the ordinary 5-column pack path until cost/depth lineage and independent NNUE acceptance are established.
