# Midday results 2026-12-19 (local, relative; nothing released)

## Search candidates on A10W + Singular (reference = same exe/net, default value)
| Candidate | Test | Result | Verdict |
|---|---|---|---|
| FutMargin=85 | fixed 25k | +21.6 [+5.1,+38.2] (306 pairs) | H1 (screen) |
| FutMargin=85 | 10+0.1 exclusive | -17.7 [-40.1,+4.5] (98 pairs) | **H0, discarded** |
| LMRDiv=175 | fixed 25k | +17.4 [+3.1,+31.7] (400 pairs, LLR +2.80) | inconclusive |
| LMRDiv=175 | 10+0.1 exclusive | -1.5 [-14.7,+11.7] (346 pairs) | **H0, discarded** |
| CorrHist=2 (pawn) | fixed 25k | +4.3 [-10.2,+19.0] (400 pairs) | inconclusive, no TC run |
| CorrHist=3 (pawn+non-pawn) | fixed 25k | +7.8 [-6.8,+22.5] (400 pairs) | inconclusive, no TC run |
| CorrHist=3 CorrMinor=1 | fixed 25k | -3.2 [-18.3,+12.0] (385 pairs, LLR -2.68) | H0-trend, stopped |
No Correction-History variant shows a gain at 25k nodes; given the FutMargin/LMRDiv experience (fixed-node signals did not transfer) no further effort until a deeper-node (>=200k) screen.

## Gen11 a11w (warm start from A10W, lam 0, lr 3e-4, 16 epochs, prev 3)
- fixed 25k vs A10W: H1 at pair 349: +22.4 [+5.5,+39.5] (final 356 pairs +24.4 [+7.6,+41.3]) - valid (load independent).
- STC 3+0.03 vs A10W (300 pairs): +11.0 [-8.0,+30.1], INCONCLUSIVE, 1 baseline forfeit (c/b 0/1). **Contaminated**: ran concurrently with the Correction-History fixed-node queue (6 games).
- Orchestrator "long confirm" vs A8F at 3+0.03, conc 8 (203 pairs): +30.0 [+9.6,+50.6] H1. **Also potentially contaminated** (overlapped the tail of the CorrHist run).
- Orchestrator status: PROMOTED (provisional) 12:25:53, "CONFIRMED" vs A8F 12:33. Per owner rule: **not a final champion**; exclusive 10+0.1 confirmation (A11W vs A10W, 300 pairs) required. A10W+Singular remains the frozen release candidate.
- a11f (p16, lam 0) training running.
