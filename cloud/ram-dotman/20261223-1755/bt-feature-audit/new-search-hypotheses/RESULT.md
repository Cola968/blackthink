# Technical gate results (private Dot cloud CPU; no production Elo)

Base source 39f631be163c849088ffe4aa9b77fdf59b7fd0fe. Three independent default-OFF source patches, each built sequentially C++20 with -O3 -DNDEBUG -pthread. All 21 selected native suites passed (three arms × test_search, test_perft, test_uci, test_n6_correctness, test_nnue_kb, test_nnue_mirror, test_tt_halfmove). This is portable/native regression evidence, not the complete release gate.

gate.py generated 100 fresh positions (seed 2026122322; 40 legal random reachables from start, 30 legal sparse positions, 30 legal advanced passer positions) with python-chess. Both engines classical, single thread, Hash=16MiB, known MAX option subset explicitly configured (not authenticated production configuration). 100 per-arm OFF comparisons each at 5k nodes vs original MAX executable: identical depth/seldepth/score/nodes/PV/bestmove each reported iteration; independent legal move and PV checks; all diagnostic counters zero. For each arm, 20 mechanism-specific ON positions at 100k nodes verified all reported PVs and choices legal, budget not exceeded, correct UCI switches advertised default OFF.

| Arm | Native suites | OFF parity | ON actual activity across 20 fixtures | Decision |
|---|---:|---:|---|---|
| NMPSparseVerify | 7/7 | 100/100 | 19/20 active; 3,015 genuinely attempted sparse verifications, 3,011 confirmed and 4 rejected | continue only with independently verified zugzwang/near-zugzwang tactical/endgame oracle before investing match time; no general gain |
| RFPTTDisagreement | 7/7 | 100/100 | 20/20 active; 23,621 nonzero margins and 6,740 actual would-be prunes blocked | paired screen negative point, CI spans zero; defer |
| LMRAdvancedPassed | 7/7 | 100/100 | 20/20 active; 3,951 genuine modified reductions | technically admissible for further paired screen with actual NNUE; no strength evidence |

No build/test failures. Test ON activity is deliberately enriched, not representative of game activation. No claimed NPS improvement. No GPU, local PC, source upload or repository change.

## RFPTTDisagreement one predeclared small screen

48 games / 24 fresh opening pairs, 8,000 nodes per move, single thread 16MiB per side. One same binary/model (classical evaluator), only treatment switch differs; both have same max subset and diagnostic switch, no production weights. Seeds 2026122324 opening and 2026122325 for 100,000 paired bootstrap resamples; 8 plies random quiet pawn/minor openings, 300 post-opening cap, natural termination only, no evaluation adjudication. python-chess independently verifies every FEN, legal move and outcome. Zero canonical exact opening FEN overlaps against earlier adaptive/pawn/capture/TT screens and 100 gate positions; inaccessible historical training/holdout inventories mean absolute overlap clearance unavailable. Not an authenticated production opening distribution.

- 16 W / 11 D / 21 L, no unfinished; 44.7917% score, 24-pair percentile-bootstrap 95% interval 32.2917–57.2917%. No significant improvement or deterioration.
- 91,665 actual would-be RFP cuts blocked over 46/48 candidate games, zero control blocks. 6,204 legal moves, all draw/mate claims correct; no node cap overruns. Wall 27.094s (not exclusive performance measurement).
- Decision: defer RFP-disagreement, do not scale or promote based on this neutral/negative-point exploratory screen. No champion Elo.

## Reproduce

From this directory:
```bash
timeout 240 ./run-technical.sh
for arm in nmp-sparse-verify rfp-tt-disagreement lmr-advanced-passed; do
 PYTHONPATH=/workspace/scratch/972cfbcc380e/blackthink-audit/.deps timeout 100 python gate.py "$arm"
done
g++ -std=c++20 -O3 -DNDEBUG -pthread -Irfp-tt-disagreement/src rfp-screen/paired.cpp rfp-tt-disagreement/build/libbt.a -o rfp-screen/screen
(time timeout 120 rfp-screen/screen rfp-screen/rfp 24 8000 300) >rfp-screen/run.log 2>&1
PYTHONPATH=/workspace/scratch/972cfbcc380e/blackthink-audit/.deps python rfp-screen/validate.py rfp-screen/rfp
```
Original design README and SHA256SUMS retained unchanged; separate RESULT-SHA256SUMS tracks new measured receipts.
