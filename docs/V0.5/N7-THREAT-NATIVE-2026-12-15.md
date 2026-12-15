# N7 native threat residual pilot — 2026-12-15

**Experimental, default OFF, no release candidate.** Built on exact N6 RC1 source ce2c46a22b145a1c72c045e2d48e13d146b188cf. Separate from exact-endgames and earlier pawn-guard branches. Local Linux g++ 14.2.0, C++20 -O3 -march=native -DNDEBUG -pthread. H512 pinned SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9. One thread, hash128 MiB, overhead 0, cleared heuristics/TT per position. No changes to search heuristics, base network, labels, user PC or Lichess.

## 1. Endgame follow-up (separate branch, three pending moves)
Independent supplemental Stockfish 11 binary SHA256 65213534a13629c0ac43bbd458d3af32096d11f08261e1c8d5ad98bbf30386bc; Threads=1, Hash=128, 20M nodes per independent free/forced search; values from side to move. Not the official SF19 judge, no tablebase certainty in these larger endings.

| index | original / SF11 forced | both endgame flags / SF11 forced | reading |
|---|---|---|---|
| 79 | b1b3 +5404cp | b1b6 +5364cp | both overwhelmingly winning; -40cp estimate |
| 214 | e6f5 mate -14 | e6d7 mate -15 | both losing, comparable delayed mate |
| 220 | g3f4 mate +19 | g3h4 mate +19 | same reported mate length |

All three preserve the reference outcome in finite searches. No official new gross verdict; scores are not perfectly comparable across differing depths. Prior endgame branch remains OFF.

## 2. Native implementation
32 input counts (16 per side): by victim pawn/knight/bishop/rook/queen — 5 geometrically attacked, 5 attacked and geometrically undefended, 5 attacked by strictly cheaper material class (pawn, minor, rook), plus enemy-attacked king-ring squares. Pawn cheap-attacker count is always zero. Geometric attacks intentionally include pinned attackers/defenders; these are not legal recaptures or exact SEE. Increments lazily reuse leaper maps and slider maps when occupancy changes do not touch prior attack rays (including blockers) and piece masks are unchanged; full refresh fallback. Child cache invalidated on make/null, parent retained on pop. Original 8-direction parallel fill and small scalar integer network; no imported engine code/weights.

- ThreatProbe: untrained fixed small classical residual, cap +/-96cp, only enabled deliberately, **diagnostic**, not the NNUE candidate.
- ThreatFile: 32 -> 8 clipped-ReLU -> 1 integer residual, cap +/-96cp, frozen base NNUE. Strict model-size/coefficients/format check and exact base BTNN checksum binding. Rejects mismatched base; clears search on UCI option change, inherits immutable model on SMP helper; default no model. No residual in hybrid or classical mode. File format BTTHREAT1, shape 32 8; one line per hidden unit (bias, output coefficient, 32 input weights), final output bias. Hidden/output scales 8, integer division by 64 truncates toward zero.
- Feature dump + NumPy trainer: fixed seed, train/val by game and position keys, canonical exclusion keys mandatory; val gate requires quantized improvement of both MAE and RMSE over raw and calibration-only control. These checks do **not** substitute for upstream verified PGN provenance, canonical mirror normalization and holdout exclusions. No actual human label rows available in this Linux environment; no actual chess fit/export performed. Synthetic planted-signal trainer selftest passed (val MAE 16.345 -> 3.666 cp; not a chess result).

## 3. Technical tests
19,053 tests of independent slow per-piece attack maps, Position::attacked and delta/full refresh parity over deterministic random legal positions and fixture moves (including EP, castling, promotion, null/unmake); base NNUE accumulator and evaluator parity with real H512. Model parser, numeric inference and net-binding test PASS. Existing C++ search and UCI suites PASS. Additional UCI loaded zero-head, two-worker SMP and failed-path rejection smoke PASS. No Windows validation.

## 4. Search screen — untrained diagnostic only
Same RC1 net, all 504 development positions. Exact 504/504 original baseline moves reproduced at 25k. Reuse existing official 2x2 verdicts ONLY when exact FEN/move already judged; count unknown separately. 12ms local off is not deterministic nor the original Windows run.

| budget | arm | known gross | unknown | changes vs local off | known rescued / introduced (both judged) | aggregate NPS |
|---|---|---:|---:|---:|---|---:|
| 25k | off | 24 | 0 | 0 | — | 1,462,046 |
| 25k | probe | 19 | 34 | 75 | 3 / 3 | 1,322,387 |
| 12ms | off | 22 | 21 | 0 | — | 1,589,949 |
| 12ms | probe | 21 | 35 | 86 | 3 / 3 | 1,281,496 |

At 25k known rescues 180,318,361; known new gross 62,110,336. 34 moves unjudged by official cached SF19 logic, so final gross total unknown (19–53). At 12ms 40 changed pairs have at least one unavailable verdict. Not valid to claim 24 -> 19 official improvement.

## 5. Separate SF11 paired finite-search check
All changed pairs from both local screens, union of free and forced moves per position, 344 independent searches at 1M nodes, 4 concurrent processes each single-thread/128 MiB. All 75/86 compared reference triplets yielded cp scores. Fixed diagnostic 150cp loss relative to SF11 free result, not N6 official gate. Unchanged positions cancel in each pair comparison.

| budget | compared changed pairs | baseline >=150cp loss | probe >=150cp loss | saved / new | direct paired score diff >=+150 / <=-150 |
|---|---:|---:|---:|---|---|
| 25k | 75 | 6 | 2 | 5 / 1 | 2 / 0 |
| 12ms | 86 | 6 | 7 | 2 / 3 | 1 / 2 |

25k direct gains case 180 +224cp and 361 +476cp; 12ms case 361 +476cp, cases 78 -152cp and 228 -194cp. Common-three case 209 changes g5e3 -> g5f4 (SF11 forced improvement from free-loss 144 to 7cp; not official verdict), case 442 and 466 unchanged. No general causal fix, no official acceptance, no match/Elo estimate.

## 6. Pure speed cost
Separate 100-position seeded 20261215 sample (from dev only for benchmarking, no training), four sequential CPU0-pinned sweeps ABBA, 100k nodes each, flags off vs all-zero valid model (no residual change but full native feature extraction and 8-hidden inference). Identical index/move/depth/score/node count for 100/100 in all four runs. Rates 1,581,476 / 1,347,998 / 1,283,964 / 1,491,776 NPS. Aggregate off 1,535,317, zero-head 1,315,202, **14.34% loss**. This misses the prior <=5% overhead screen; no strength promotion. Local Linux timing, not Windows PGO. Earlier same-tree precheck during other workloads excluded from final speed result.

## 7. Decision and Claude handoff
Reject hand-coded ThreatProbe and current speed cost as a production change. Preserve the implemented feature/kernel/trainer as isolated prototype, not a second training marathon. No more guessed weights or dev-fitting.
On Windows with the already reconciled 400k human pack, prepare:
- input.tsv: numeric case ID TAB full FEN (no header). Only independent human train/val rows, actual accepted labels, never dev/515/sealed holdout.
- metadata.csv: case,game_id,position_key,split,teacher_cp (STM units); canonical key convention must match exclusion list and earlier verifier.
- excluded.csv: position_key,game_id, locally assembled from original exclusions including mirrored FENs and sealed holdout (game_id blank allowed when unavailable for a suite). Do not publish private holdout. Verify coverage upstream, run the established pack verifier locally. No new human-receipt bypass.

Build and run:
```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --target blackthink test_threat test_search test_uci bt_threat_features bt_threat_screen
ctest --test-dir build -C Release -R '^(threat|search|uci)$' --output-on-failure
# First execute the trainer's synthetic self-test; then only on reconciled pack:
python tools/n7_threat_train.py --selftest
bt_threat_features H512.bnn < input.tsv > features.csv
python tools/n7_threat_train.py --features features.csv --metadata metadata.csv --excluded excluded.csv --base-net H512.bnn --output threat.txt --report fit.json
```
For Windows use actual executable paths and PowerShell/cmd redirection that preserves UTF-8/ASCII, or subprocess. Build test_search/test_uci separately before running those CTest names if not already built. If the val gate fails, no model is exported; stop. If it passes, run the exact same base binary and net with ThreatFile, include 25k/12ms and NPS, then decide whether optimizing feature cost is justified. No training on any test position. A reduction in teacher disagreement is not a reduction in gross mistakes. Only if the measured fixed-time result and independent holdout improve, followed by matched SPRT and stability, consider enabling.

Raw results in artifacts/n7-threat-native. SF11 is a separate judge only. The actual learned residual is pending only because original human pack is on Windows; do not make a release claim.
