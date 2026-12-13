# N6 exact reuse and throughput experiments (2026-12-13)

Parent: chatgpt/n6-throughput, 5b105bd26af60c556bd6b60268e26bbb78aa9020.
No change to the live engine, incumbent teacher, production data or release status.
All measurements below were on the development Linux executor, not the owner's Ryzen.

## Exact fresh-label cache

Full six-field FEN + engine SHA-256 + NNUE SHA-256 + nodes + hash + fresh/ fresh-sparse policy uniquely pin a label. SQLite keeps exact results and a disk-backed set of newly planned FENs. Only receipt-verified native blocks are imported; conflicting results and changed sources fail closed. No equivalence is assumed between different teachers or retained-TT searches. Existing retained-TT N5 labels must not enter this cache. Holdout/validation sources are excluded upstream. Preserve the provenance of the original labels and deduplicate the eventual training pack.

Integration fixture: 96 requested positions consisting of 24 distinct real-format FENs repeated four times. Exactly 24 searches, 72 avoided; the complete materialized TSV matched all 96 independently searched fresh results byte-for-byte. A second identical request needed zero searches. Teacher mismatch and damaged receipt rejected. This is a deliberately repeated fixture, NOT a measured hit rate for new selfplay data. At 500 actual searches/s, a 75% cache-hit rate gives a theoretical 2,000 requested rows/s before cache overhead, not 2,000 fresh searches/s.

Example (own training-only full FEN jobs, strictly increasing IDs):
```sh
python tools/n6_exact_label_cache.py plan --engine ENGINE --net NET --input jobs.tsv --cache labels.sqlite --out missing.tsv --train-only-confirmed
python tools/n6_label_blocks.py --engine ENGINE --net NET --input missing.tsv --out missing-labels --workers 1 --native-workers 12 --block 5000 --execute --exclusive-cpu-confirmed
python tools/n6_exact_label_cache.py ingest --engine ENGINE --net NET --input missing.tsv --cache labels.sqlite --campaign missing-labels --train-only-confirmed
python tools/n6_exact_label_cache.py materialize --engine ENGINE --net NET --input jobs.tsv --cache labels.sqlite --out complete.tsv --train-only-confirmed
```
If plan reports zero new searches, skip generation and ingest. Use the same hash/nodes/policy throughout. Materialization fails on missing IDs. Output remains quarantined until normal pack and split checks.

## Experimental slider lookup

Opt-in only: build with `-DBT_EXPERIMENTAL_PEXT -march=x86-64-v3` on a BMI2-capable host. Without the flag the original ray paths remain. No automatic production promotion. Precomputed rook (102400) and bishop (5248) attacks, immutable/thread-safe local statics. Tested 1,602,944 exact attack comparisons, perft 14/14, differential SEE: 46,281 positions, 1,358,790 moves, 12,229,110 threshold comparisons and 174,333 exact comparisons, zero mismatches. The full fixed-node TSV agreed in 1,320 comparisons. ABBA elapsed-time throughput ratios (candidate / baseline): archived A1 H512 fresh 0.955, retain 1.044; synthetic H768 fresh 1.032, retain 1.003. Thus not a demonstrated general acceleration. Test using the experiment macro for both engine and attack table test. Keep disabled until target-hardware benchmark wins.

## Mixed-budget pilot (NOT production approval)

`tools/n6_budget_probe.py` compares candidate budgets against fresh 40k labels on a pinned representative training sample. It prints CP-only mean error, mate-score changes, move changes and a conservative severe error gate. Set --hard-fraction to actual share needing full 40k labels; speed estimates are node-cost projections, not measured production throughput. The user must confirm representative own training-only input and exclusive CPU. The script never changes training settings.

Technical pilot on 240 generated development FENs with archived H512 (not the final N6 teacher):
| Representative budget | CP MAE | >=150 cp or changed mate | Projected labels/s if 25% stay at 40k, baseline 500/s |
|---:|---:|---:|---:|
| 4k | 41.44 | 13/240 | 1536 |
| 8k | 30.68 | 11/240 | 1247 |
| 12k | 22.91 | 10/240 | 1051 |
| 16k | 18.85 | 8/240 | 907 |
| 24k | 11.29 | 3/240 | 714 |

Every budget failed the fidelity gate. Do not label shallow positions as 40k or adopt these projections for N6. The actual representative pilot must run on the chosen teacher and independently validated sample, then require time-SPRT and blunder tests if a mixed-budget candidate is considered.

For 2,000 fresh 40k labels/s, the engine must sustain approximately 80 million aggregate search nodes/s (versus about 20 million at 500/s). Optimizing duplicate requests does not change this physical work requirement for unique positions. Stage the unchanged 40k campaign into verified prefixes and train on existing native data before expanding; no compulsory wait for all 25M labels.
