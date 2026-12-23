# NMPSparseVerify independent targeted correctness gate
Base MAX 39f631be163c849088ffe4aa9b77fdf59b7fd0fe + independent default-off local NMPSparseVerify patch. No source modifications in this test. Classical, same exact library for all three arms: mode0 OFF, mode1 ON, mode2 diagnostic NoNMP reference. No champion or held-out material.
Independent oracle: python-chess 1.11.2, seed 2026122351. Generate novel sparse legal positions from random KQ vs K+minor/rook, plus random KQK; independently enumerate exact mating moves. Three tempo-sensitive forced-mate-in-two-ply fixtures: defender noncheck, own nonpawn, >=4 legal moves, <=3 nonpawns; every legal move allows immediate opponent checkmate (exhaustive legal replies listed). A hypothetical pass does not allow immediate mate. This proves a bounded tempo-sensitive mating phenomenon, not full tablebase WDL zugzwang (pass may still lose later). Also 7 terminal mate, 4 terminal draw and 12 exact mate-in-one fixtures, including halfmove-100 precedence. No sealed games or tables read.
For each of 26 fixtures, run all 3 modes at fixed depth6, then independent internal negamax probe at ply1 depth6 using fresh Search. In tempo-sensitive fixtures use nonPV alpha/beta -10001/-10000; disable RFP and futility for the internal test only to isolate NMP and prevent RFP bypass; all other source unchanged. Check internal bound class, diagnostic counts, root score/legal best move and return state restoration. Internal nonPV scores are bounds, not exact mate distances. Terminal root search returns no move and default score; internal mate-vs-draw checked explicitly.
Outcome: all 78 mode-fixture rows independently validated, all 3 real root searches per tempo fixture returned exact mated-in-two-plies score -31998. In targeted internal bounds:
| fixture | OFF (erroneous fail-high) | ON (correct fail-low) | NoNMP reference (fail-low) |
|---|---:|---:|---:|
| 7 | -1009 | -31995 | -31993 |
| 8 | -1018 | -31997 | -31995 |
| 9 | -1008 | -31995 | -31991 |
Each ON result made exactly one sparse verification, 0 confirmations and 1 rejection; all three prevented an objectively false fail-high (all actual legal moves are forced into mate, below beta). State restored for all probes (position/FEN/key, keys size, verification guard). Existing production root choice/score unchanged in these tests. Actual mechanism-specific correctness win, not general Elo/playing-strength result; fixture is deliberately enriched, cutoff threshold artificial and RFP/futility suppressed. Next step with authentic champion net is independent paired fixed-node/time screening, subject to strict benchmark contract, plus exact tablebase WDL corpus separately sourced and verified. Do not promote.
Reproduce from bt-feature-audit:
```bash
PYTHONPATH=/workspace/scratch/972cfbcc380e/blackthink-audit/.deps python nmp-oracle/generate.py
# fixtures.tsv is category and fen from fixtures.json, one row per fixture.
g++ -std=c++20 -O3 -DNDEBUG -pthread -Inew-search-hypotheses/nmp-sparse-verify/src nmp-oracle/check.cpp new-search-hypotheses/nmp-sparse-verify/build/libbt.a -o nmp-oracle/check
timeout 45 taskset -c 2 nmp-oracle/check nmp-oracle/fixtures.tsv >nmp-oracle/results.tsv
cd nmp-oracle
PYTHONPATH=/workspace/scratch/972cfbcc380e/blackthink-audit/.deps python validate.py
```
Artifacts: generate.py, fixtures.json/tsv, check.cpp, results.tsv, validate.py and validation.log. No GPU or external transfer.
