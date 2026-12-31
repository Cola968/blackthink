# Ram recovery + Teacher XL reference (RESEARCH_ONLY)
31 December 2026. Separate private branch; no changes to main, no training or champion promotion.

G4 original archive: 4,963,727 rows, preserved. Final quarantine 4,612,012 conditional rows, private delivery via [G4 draft](https://github.com/Cola968/blackthink/releases/tag/untagged-fbfdcf45015fc31d6c95). Opus controls final G4 clearance.

## Actual tests
- V6 transaction/checkpoint and overlay synthetic tests passed (precommit rollback; postcommit recovery; idempotent publication; archive gate; distinct lineage; actual subprocess identity tests; strict prior/hold/Binary record membership and invalid WDL rejects). No production controller integration and no real production launch.
- Teacher XL EVAL-only synthetic protocol + fake UCI end-to-end: 3 fixed-node label queries, 16 legal complete fake continuations, 19 process exits; negative tests reject unsupported MultiPV, overbudget, incomplete or duplicate roots, and bad source/hold/identity. No actual engine start.
- Existing roots audit: 7,644 unique prefixes, all opening phase; 444 known-path hits and 429 held GIDs. No eligible mid/endgame roots. The 869 full ledgers are prior production or testing; no reuse. Fresh source generation core synthetic tests passed.
- Actual Kaggle notebook UI 00:06 / 30 hrs and Dual T4 selectable; no activation, no GPU utilization claimed.

## Reproduce isolated synthetic checks
Python 3, python-chess, NumPy; run in isolated temporary directory on approved Linux cloud. In a checkout, make `fake_uci.py` executable before running fake UCI tests. From this directory use `python -B test_v6_checkpoint.py`, `python -B test_v6_overlay.py`, `python -B test_teacherxl_checkpoint.py`, `python -B test_runner.py`, and `python -B test_source_gate.py`. No physical data or native engine needed.

## Outstanding
V6 requires ≥4 GiB + exact wave reserve and positive prior process exclusion, independently validated source allocation, full legal game replay/BTD-row binding, one atomic transaction and durable owner-only archive. Current storage below guard; no restart. Read-only baseline overlay is an independently tested primitive, not a fully integrated controller. No claim of clean old-process exit.
Frozen G3 UCI lacks native MultiPV; reference protocol cannot silently substitute multiple 5k searches. Wait for explicit Opus policy and verified fresh root/holdout inventory. No training on Ram's side pending G4/WDL clearance and Opus coordination. Actual pilot measure rate first, no promised 500/2000 roots.
All own labels only, no local resources and €0.