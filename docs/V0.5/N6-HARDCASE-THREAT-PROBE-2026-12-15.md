# N6: independently reproduced common-three errors and offline Threat probe

Date: 2026-12-15. **No candidate, no release, no production changes.**
Exact RC1 sources: ce2c46a22b145a1c72c045e2d48e13d146b188cf. 26 source/build/instruction files checked against Git blob hashes. Linux g++ 14.2.0, C++20 -O3 -march=native -DNDEBUG -pthread. This is not the Windows PGO release binary.
Engine SHA256: 0e84204d9d340322c42ff0324d55d170877b84094a783a885c8161dd38aa491a.
H256: 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5.
H512: 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9.
Fresh UCI process per run; Threads=1, Hash=128 MB, Move Overhead=0, OwnBook=false, explicit EvalFile. No training on suite positions.

Claude's [2x2 results](https://github.com/Cola968/blackthink/blob/96f9521d2c85f5e091d5f2ed8fddb8f457d417a1/docs/V0.5/N6-2X2-RESULT-2026-12-15.md) identify 209, 442, 466 as gross for all six nets at both budgets. The four newly exported nets were not available locally. Controls reproduced all six original 25k moves. 30 free searches plus 18 forced H512 searches; see raw JSONL. Values below are moves, not new independent judge labels.

| Case/net | 25k | 100k | 400k | 1M | 2M | Reference |
|---|---|---|---|---|---|---|
| 209 H256 | g5e3 | g5e3 | g5e3 | g5e3 | g5d2 | g5d2 |
| 209 H512 | g5e3 | g5e3 | g5h6 | g5d2 | g5d2 | g5d2 |
| 442 H256 | d5f4 | c5c4 | c5c4 | c5c4 | d5f4 | d5f6 |
| 442 H512 | c5c4 | c5c4 | d5f4 | d5f4 | d5f4 | d5f6 |
| 466 H256 | f6c3 | e7d8 | e7d8 | e7d8 | e7d8 | e7d8 |
| 466 H512 | f6d4 | f6d4 | f6e5 | e7d8 | e7d8 | e7d8 |

209 and 466 recover the reference at higher budget; 442 remains wrong at 2M on both. Intermediate different moves were not newly judged. Forced scores have different achieved depths and are not an exact same-depth minimax comparison. Prior [common-nine investigation](https://github.com/Cola968/blackthink/blob/39496b80c6b5ac6dbda1017e9f61889576cb691d/docs/V0.5/N6-COMMON9-JUDGE-AND-CAUSES-2026-12-15.md) remains relevant; known false RFP bounds must not be relabeled as proven feature defects.

Separate supplemental Stockfish 11 check at 5M nodes on case 442 (not used as training teacher, not substituted for official judge): free d5f6 -33cp; forced d5f6 -44, d5f4 -337, c5c4 -276. Scores from black-to-move perspective. SHA256 65213534a13629c0ac43bbd458d3af32096d11f08261e1c8d5ad98bbf30386bc. Finite-search evidence only.

## Offline prototype
24 cheap count features: per side attacked pawn/knight/bishop/rook/queen counts; geometrically attacked and undefended counts; enemy-attacked squares in own king 3x3 ring; attacked and absolutely pinned piece count. Geometric attacks are not SEE or legal recaptures. Root-child scan: 67 legal moves, make/unmake FEN and key checks. Reflection and undefended/defended queen self-test passes.

| Case | move | NNUE raw cp (root perspective) | own attacked king-ring squares | own undefended attacked pieces | opponent undefended attacked pieces |
|---|---|---:|---:|---:|---:|
| 209 | g5e3 | -178 | 3 | 0 | 1 |
| 209 | g5d2 | -229 | 3 | 0 | 0 |
| 442 | c5c4 | +6 | 3 | 0 | 0 |
| 442 | d5f4 | -46 | 3 | 0 | 0 |
| 442 | d5f6 | -49 | 3 | 0 | 0 |
| 466 | f6d4 | -170 | 4 | 0 | 0 |
| 466 | f6c3 | -253 | 4 | 0 | 1 |
| 466 | e7d8 | -251 | 0 | 1 | 0 |

466 provides a plausible king-safety signal, but the correct move also exposes a bishop. 209's bad move threatens an undefended bishop; naive threat reward could worsen it. 442's simple counts fail to explain the reference move; the pawn ending / blockade and deep search path merit separate investigation. These are hypotheses, not causal proof. No hand-fit weights to the three cases.

## Reproduction (from repo root, GNU C++20)
```sh
g++ -std=c++20 -O3 -march=native -DNDEBUG -pthread -Isrc tools/n6_threat_probe.cpp src/position.cpp src/movegen.cpp src/eval.cpp src/nnue.cpp src/evaluator.cpp src/sha256.cpp -o threat-probe
./threat-probe --selftest
python tools/n6_hardcase_sweep.py --engine ./BLACKTHINK --h256 H256.bnn --h512 H512.bnn --output sweep.jsonl
# Input is one "numeric_id full FEN" line each. Root mode emits STM cp and features; default emits each legal child in root perspective.
./threat-probe H512.bnn --root < independent-human-fens.txt > features.csv
python tools/n6_threat_fit.py --features features.csv --metadata metadata.csv --output fit.json
```
The fitter is an offline fixed-ridge screen, not an NNUE architecture change. It compares raw eval, fitted score calibration, and calibration+features on the same labels; checks exact ID coverage and game/position-key split disjointness. Synthetic fixtures confirm the fitter can recover a planted feature signal (not chess evidence). It needs NumPy and metadata (case,game_id,position_key,split,teacher_cp). Use only reconciled independent human train/val data, canonical keys including mirror handling, not dev504/515/holdout. Teacher_cp is STM and must share the evaluation units. Verify label conventions before execution; it cannot establish provenance itself.

## Decision
1. Windows owner: export feature CSV for both H512 and 400k/WDL (SHA a922a73c5d2cf31a4672502f1fb9b43bda8cccca71e5fe612135fb877b48f33a) on the already reconciled independent pack. Fit separately with identical metadata and same train/val split. A feature model must outperform the calibration-only control on held-out teacher error and improve ranking of separately labeled independent quiet/tactical candidate pairs. Mere improvement of teacher MSE does not prove playing strength.
2. Only if both signals improve, integrate a guarded residual (separate branch), verify feature refresh/increment parity, compare NPS versus same baseline, then judge full 504 and new independent tests at 25k and 12ms. Proposed early speed screen: <=5% NPS loss. It is not a release gate waiver. Use the sealed holdout only for the chosen candidate; require non-regression SPRT before release. No training on the three error positions.
3. For 442 specifically, inspect the first path/score divergence at equal depth on the reference/incorrect moves; review previously established RFP witness rather than assume the feature probe cures it.
4. If held-out feature signal is absent, discontinue this minimal feature family; not a disproof of all Threat-NNUE. Do not start a full new training merely because three hand-selected positions can be separated.

The three cases are diagnostic, not independent validation. No real-data fit or candidate game/search test was possible locally: latest net and reconciled human pack reside on the Windows host. This branch is offline diagnostic tooling only.
