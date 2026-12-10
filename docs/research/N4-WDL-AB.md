# Own-data WDL fit and Huber experiment
Fit ordered-logistic WDL on training positions only, verify checksums and game split, evaluate against the untouched validation split. Unknown outcomes are excluded.
```
python tools/n4_wdl_calibrate.py --pack PATH --out new-calibration.json --own-data-confirmed
```
K and d are centipawns. This is descriptive calibration, not a new teacher or an automatic training change. Position rows are correlated within games; never report row-level confidence intervals as game-level evidence. Inspect per-material and game-level diagnostics before changing the target.

A/B: run the existing GPU trainer sequentially, same pack and frozen N4 checkpoint, identical architecture, optimizer, seed, batch, six epochs, LR and WDL mix. Arm A --objective sigmoid-mse; arm B --objective huber --huber-delta 0.1. Both log identical validation MSE for fair selection; record held-out WDL NLL separately, export parity and actual match results. Use the same audited 25% replay pack, which is not the same as --wdl-lambda 0.25 (game-result weighting). Do not resume a checkpoint with another objective. GPU smoke and real match acceptance pending; no external labels.
