# N6 case 442: causal pawn-ending evaluation intervention

2026-12-15. **Experimental, default OFF, not a release fix.** Based on unchanged RC1 source ce2c46a22b145a1c72c045e2d48e13d146b188cf. Linux g++ 14.2.0, -std=c++20 -O3 -march=native -DNDEBUG -pthread. 1 thread, hash128, Move Overhead 0, OwnBook false, fresh game per position. H512 net SHA 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9; H256 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5. Final UCI binary SHA 8533e25c86774e7a265dd224d01ba8d3b0c9a6cea6622213e6bb4a653b993b8d, direct screen eb2ff0e94f960d29fc2b5971897061593cd956c92f1a0c6c3cf80b2461ea6fce. No weights, labels or production search rules changed.

## Causal witness
Root FEN 8/7p/6pP/2pnk1K1/B7/P7/1P6/8 b - - 1 48. Prior official SF19 free reference d5f6; old c5c4 gross. Independent SF11 (supplemental only) 5M nodes confirms d5f6 (-44cp forced) vs c5c4 (-276cp forced), free d5f6 -33cp.
- After d5f6 a4c2, H512 RC1 1M chooses f6g8, -414cp; SF11 5M chooses f6e4, 0cp.
- After d5f6 a4c2 f6e4 c2e4 e5e4, H512 2M evaluates White +219cp (b2b3), SF11 5M evaluates White 0cp (g5f6).
- With only Blackthink's existing classical evaluation switched on globally, the same pawn position at 2M gives +30cp and g5f6. This is diagnostic only, not a candidate.
- Replace NNUE by the existing classical eval only for pure pawn endings: original root H512 now d5f6 at 25k and 2M, and after d5f6 a4c2 chooses f6e4 for all three measured budgets. But the broad arm produces two known new gross errors on H512 and one on H256 at 25k. Rejected for release.
- Restricting to advanced blocked pawn alone failed H512; restricting to equal pawn material, 1–3 pawns each, restores d5f6 at 25k for both nets. A further 2–3 threshold failed H512. Final candidate deliberately uses 1–3; the choice was made on dev observations, so independent validation is mandatory. This resolves a low-budget instance, not all budgets or the full N6 problem.

## Actual patch
New experimental UCI option PawnEndgameClassical (0 default/off, 1 broad diagnostic, 2 small balanced pure pawn endings). No FEN/key or move-specific exceptions, no learned weight changes. Condition is entirely position-based. Accumulator updates remain active and promotion restores normal NNUE. Toggling clears search/TT state; SMP helpers inherit the setting. Mode 2 is NOT recommended for H256 based on one new confirmed gross case 396. Mode 1 also has known regressions.

Final H512 UCI sweep:
| Nodes | Off | Mode 2 |
|---:|---|---|
| 25k | c5c4 | d5f6 |
| 100k | c5c4 | d5f4 |
| 400k | d5f4 | c5c4 |
| 1M | d5f4 | d5f4 |
| 2M | d5f4 | d5f4 |

Separate sequential 12ms repeated case 442, 12 fresh starts per arm: off c5c4 12/12; mode2 d5f6 12/12. Linux timing is not Windows strength evidence.

## Full 504 dev screen (final H512 build, 25k)
All 504 off moves match the historical 2x2 gate. Mode2 changes exactly two:
- 442 c5c4 -> d5f6 (known official free reference, supplemental judge supports correction).
- 79 b1b3 -> b1b6 (official forced score unavailable; mandatory adjudication). SF11 5M gives +5309 cp for old and +1472 cp for new vs free +5354. Both are strongly winning by this finite judge, but its cp loss is large; do not assume non-regression under official gross definition.
Known official gross: off 24, mode2 23 plus 2 unknown forced scores (79,442). **Do not call this 23/504 officially.** All other 502 moves unchanged. H256 preliminary screen: one new known gross (396), 31/59/442 forced unknown; no cross-net release.

Full sequential local 12ms screen: off 23 known gross +22 unknown moves, mode2 22 known gross +25 unknown. All 504 returned legal moves and completed a PV in final screen. Mean aggregate nodes/time NPS (not a controlled speed bench): off 1,524,636; on 1,491,642 (~-2.2%). Time jitter changes moves even without a patch; cannot use these incomplete judge lookups as official counts.

## Tests and reproduction
Build from repo root with GNU C++20, commands below.
```sh
g++ -std=c++20 -O3 -march=native -DNDEBUG -pthread src/{main,uci,search,position,movegen,eval,nnue,evaluator,sha256,tt,see}.cpp -o blackthink
g++ -std=c++20 -O3 -march=native -DNDEBUG -pthread -Isrc tools/n6_pawn_endgame_screen.cpp src/{search,position,movegen,eval,nnue,evaluator,sha256,tt,see}.cpp -o screen
g++ -std=c++20 -O3 -march=native -DNDEBUG -pthread -Isrc tools/n6_pawn_endgame_test.cpp src/{position,movegen,eval,nnue,evaluator,sha256}.cpp -o test-pawn
./test-pawn H512.bnn
./test-pawn H256.bnn
./screen H512.bnn 0 suite.tsv 25000
./screen H512.bnn 2 suite.tsv 25000
```
suite.tsv includes index and FEN tab-separated; 12ms can be passed as last argument instead of 25000. Use identical suite/order. Unit test passes for both nets (fallback, promotion, rollback, accumulator parity, material guard). All raw logs in adjacent artifacts folder. No SF source or weights imported. The supplemental judge is not the teacher. The raw pawn-path diagnostic contains some unsupported UCI diagnostic names; those runs are not used as ablation evidence.

## Mandatory next decision
Windows owner: run original RC1 binary built with this isolated diff and identical H512, option PawnEndgameClassical value 2 vs 0. First adjudicate 79 and 442 at official SF19 configuration; then complete paired 504@25k/12ms and 515, speed, and non-regression. Run exact same one-factor test on 400k-WDL only as separate comparison, not assume effect transfers. Sealed 600 holdout only after selecting candidate, no tuning on it. If 79 is gross or effect fails on the independent tests, do not release; investigate a genuinely calibrated pawn-ending evaluator. This patch is counterfactual evidence for the 442 evaluation weakness, not proof of a generally safe endgame solution or a permanent resolution of 442 at all budgets.

Exact RC1 standard search and UCI test programs compiled against this candidate: both passed (exit 0). See logs.
