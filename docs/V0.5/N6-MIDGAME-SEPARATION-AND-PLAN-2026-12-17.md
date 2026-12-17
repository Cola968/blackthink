# N6 midgame weakness: scale vs NNUE vs search (quiet single-core measurement) and prepared experiments, 2026-12-17

Diagnostic only. Positions come from A8F external-calibration games (moves 12-24, 300 lost + 300 drawn, seed 1); they are **measurement positions, not training data** and must never enter training. Reference = Stockfish 64k nodes (judge only, never a teacher). One core, no GPU. Scripts: `tools/analysis/mid_sep.py`, `mid_sep_analyze.py`; data `artifacts/n6-a8f-analysis/mid-sep*.{json,jsonl.gz}`.

## Measured (n=600, side-to-move POV, cp capped +-1000)
| A8F budget | bias vs SF64k (all) | lost | drawn | MAE |
|---|---|---|---|---|
| 1 node (static+qsearch) | +70.3 | +87.3 | +53.2 | 86.8 |
| 2.5k | +53.7 | +65.1 | +42.4 | 67.0 |
| 5k | +46.7 | +57.8 | +35.6 | 60.9 |
| 10k | +42.6 | +52.5 | +32.7 | 56.5 |
| 25k | +37.0 | +45.1 | +28.9 | 51.1 |
| 64k | +31.7 | +37.9 | +25.6 | 47.3 |

Stockfish 8k vs 64k on the same positions: bias +3.9, MAE 15.6 (SF is far more stable at equal nodes).

## Separation
1. **Scale (largest part, measured).** Fit SF64k = s*A8F64k + c: slope 0.81 overall, **0.62 on quiet positions (|sf|<200, n=568)**, intercept -23. A8F's cp scale is stretched ~1.6x relative to Stockfish in quiet positions. After this linear rescale the remaining bias is +21 (1 node), +12 (2.5k), +6 (10k), 0 (64k by construction); MAE 44 / 35 / 31 / 28. So most of the "+53 cp optimism" is a **scale difference, not a proven error** (it matters for pruning margins and the cp-fixed thresholds, not for move choice per se). Caveat: the scale of the two engines is not defined by the same convention; the slope is a calibration fact, not a strength fact.
2. **Remaining optimism is small but real in lost games**: lost minus drawn bias gap is ~+12 cp at every budget (not rescaled), i.e. a second, much smaller effect that grows with depth-independent NNUE bias.
3. **NNUE vs search**: deeper search shrinks error monotonically (MAE rescaled 44 -> 28 from 1 node to 64k). Static eval is on average 38 cp (raw) more optimistic than its own 64k search, MAE 55, and the correction is larger in lost games (-49) than drawn (-28). Interpretation: the net's static error in the positions it later loses is larger; search at normal game budgets only partly repairs it (hypothesis for the cause; the measurement itself is proven).
4. **King safety (candidate NNUE weakness)**: bias at 10k by minimum pawn-shield count of the two kings: shield 0: +87 (n=22), 1: +50 (n=231), 2: +37 (n=285), 3: +26 (n=62). Monotone, but n is small for shield 0 and shield correlates with phase/side; treat as hypothesis. Queens/pawn count/material buckets show no clear pattern (queenless +39 vs +44).
5. **Teacher budget (label accuracy vs SF64k judge, rescaled MAE)**: 2.5k 34.9, 10k 31.2, 64k 28.1; raw MAE 67 / 56.5 / 51 (25k) / 47. Diminishing returns: 10k gets ~half of the gap between 2.5k and 64k; 25k adds ~3 cp raw MAE more. This is label noise vs a judge, not yet training value (needs a trained net).

## Source reading (subagent, code only, nothing run) - hypotheses
No post-eval scaling (rule50) in RC1 while Fable/Opus scale (cosmetic at moves 10-25); king buckets unmirrored (8x768 rows, training signal split in two); CorrHist/ContHist/IIR/LmrAdapt default off; **no TT-eval reuse** (every node calls evaluate; no eval in TT entry); RFP margin not scaled by `improving`; NMP only `eval>=beta`; `improving` has no ply-4 fallback; qsearch captures only. Scale constants SCALE=400/QA=255/QB=64 equal the references (so no code scaling bug).

## Prepared (not run; all loud work starts after 2026-12-18 09:00)
- `tools/n6_cross2x2.py`: 2x2 {old,new search} x {old,new NNUE}; 5 paired matches (NO-OO, ON-OO, NN-OO, NN-NO, NN-ON), same openings and budget (3+0.03 and 10+0.1, 300 pairs); interaction reported descriptively.
- New teacher generation design (own labels only, own search as teacher): (a) positions from own selfplay *train* games only, ply 14-60, quiet, excluded against `exclude-keys.hex` + all test/SPRT/holdout keys; (b) "difficult" = own-engine disagreement: |static(1 node) - search(10k)| above the 75th percentile, stratified by king-shield 0-1 and pawn-structure classes (not by any single known position); (c) labels with budget 10k (default) vs 25k on a 50k-position pilot, trained with identical recipe, compared by fixed-node SPRT vs A8F and by the 504/515 gates; 2.5k/5k/10k/25k label-noise table above is the pre-check; (d) training and test data physically separate directories, key-disjointness check before every train.
- Search experiments to build first: `claude/n6-search-candidates` (TMStopPct 100, TMMtg, RFPImp, NMPEvalR, QStaleLazy, LiteLegal) + one-factor screens: CorrHist, ContHist, LmrHist/LmrAdapt, BadCaptOrder; then TT-eval reuse (code change, branch of its own). Codex takes the SoftTimePct/RootEffortOrder ablations.
- Coordination: Codex's last heartbeat 16:51; split recorded in the coordination file.

No Elo claim; nothing here is a strength result.
