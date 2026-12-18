# N6 strength development since 2026-12-14 (reconstruction; local relative measurements only)
Rule: SPRT results from different time controls, fixed-node vs clock, early stops and different opponents are **not added up and not converted into an absolute Elo**. Sources: coordination file, `N6-GEN2-PLAN-2026-12-16.md`, `gen2-run/auto/results.jsonl`, `external.jsonl`, `queue/` and `ctl9/` logs (see `N6-RESULTS-2026-12-18.md`).
## 1. Measured links (each only valid for its own match: pair of engines, TC, stop rule)
| link | test | result | note |
|---|---|---|---|
| H512-25M net vs N5.1 | SPRT H1 | +52.6 (213 pairs) | net only, same search family |
| RC1 package (H512-25M + search) vs N5.1 production | 60+0, 70 games | +75.6 [+30,+124] | early stop, bullet |
| c vs H512-25M | fixed 25k / STC 3+0.03 | +22.3 / +26.9 [+7,+47] | |
| c3 vs c | fixed | +23.1 | |
| c4 vs c3 / c4 vs 25M | fixed / STC | +13.1 / +65 (200 g) | small sample |
| A5 vs c4 | fixed / STC | +29.7 [+9,+51] / +30.2 [+9,+52] | |
| A6 vs A5 | fixed / STC | +66 [+33,+100] / +81 [+45,+118] | early stops |
| A6F vs A6 | fixed / STC | +70 [+35,+106] / +54 [+26,+84] | lambda 0 (score only) |
| A8 vs A6F | fixed / STC | +24.1 [+6,+42] / +1.2 [-18,+20] | STC inconclusive: A8 provisional only |
| **A8F vs A8** | fixed / STC | +78 [+47,+111] / +41 [+16,+67] | lambda 0 again; champion |
| Gen9 A9/A9W/A9F vs A8F | fixed | -125 / -36 / -64 | rejected; control: X -2.7, W2 +4.7 (not significant) |
External (10+0.1, 50 pairs per opponent, relative to the opponents, not absolute): Stash30 A5 +85 / A6F +151 / A8F +196; Stash33 -89 / -14 / -14; Stash37 -276 / -220 / -182; Sonnet -355 / -200 / -177; Opus -382 / -173 / -230; Fable -531 / -323 / -372 (CIs about ±60...±150, 100 games each). Against the same opponents, A5 -> A8F improved on average ~+90 Elo for the three Stash engines (rough, CIs wide); the LLM opponents show no stable trend.
## 2. Answers
- **What is in A8F:** only NNUE net generations (data/teacher/lambda generations c -> c4 -> A5 -> A6 -> A6F -> A8 -> A8F) on top of the RC1 search with default settings. No search option is active in A8F.
- **Confirmed search gains not yet integrated: none.** Early-stop H1 screens (3+0.03 or 10+0.1): IIR +19.6 (but +8.3 [-3.3,+20] over 500 pairs at 10+0.1), Singular +44.2 (87 pairs), BadCaptOrder=2 +29.0 (168 pairs). These are screening signals that overestimate; fixed-sample confirmations (400 pairs, reversed openings) are running (`gen2-run/queue2`). TM options, CorrHist, CaptHist, LMP, LmrCut, QDelta are refuted.
- **Real progress vs N5.1:** the only direct measurements are H512-25M vs N5.1 (+52.6) and RC1 vs N5.1 (+75.6 at 60+0). A8F has **never been matched directly against N5.1**. Summing the chain (>+300 raw) would be invalid (different stops/TC/fixed-node, regression to the mean after selection, sibling candidates). The direct A8F-vs-N5.1 match (100 pairs 10+0.1, default and best candidate) is part of the queued calibration (`n6_final_calib.py`).
- **"Is 3220 too low?":** the 3220 figure is not recorded anywhere in the repository docs or logs I can search, and no CCRL-scale anchors for Stash 30/33/37 or the LLM engines are stored; I cannot say it is too low or too high. With rating anchors supplied (published numbers for the exact opponent versions), the performance vs the three Stash engines could be turned into one local estimate; A8F's mean vs Stash 30/33/37 is about 0 Elo (+196, -14, -182), i.e. roughly at the average of those engines - **but their ratings are not in our files**, so no absolute figure is claimed.
- **"Could 3350 be reached after integrating today's search gains?":** not supportable. No search gain is confirmed, early-stop effects are inflated, and gains from single options measured at 3+0.03 are typically smaller at longer TC and not additive. Only the combined-candidate calibration can answer it, and it will give relative numbers only.
## 3. Prepared, forgotten or never retested on A8F (to schedule)
1. **Search constants tuned for the old net** (RFP/futility/NMP margins, aspiration, LMR table in cp): A8F's cp scale is ~1.6x stretched vs Stockfish (mid-sep study); margins were never re-tuned -> SPSA (`spsa_done: false`) never run. Highest expected value after the combo.
2. Options built but never measured on A8F: ThreatFutility / ThreatLMR / ThreatOrdering, GuardKingPressure, GuardRootLMR (only earlier on the N5.1 base), NodeTM, TM07, CorrExcl/Minor/Major/Cont2, LmrFrac, ProbCut/Razor/HistPrune with longer samples (all positive-trending but inconclusive today).
3. ContHist +5.8, LmrHist+LmrAdapt +6.4, BadCaptOrder=1 +4.1 (3+0.03, inconclusive) - the 'combo-iir-cont-lmr' was skipped by the <2-positive-singles rule.
4. 2x2 cross test (`n6_cross2x2.py`), WDL follow-up checks, Arm D relabel (N5), wider/king-bucket-mirrored nets, step-matched controls (X recipe is the first), data from a *stronger teacher than the net itself* (A8F teacher at 10k showed no demonstrated gain, RL100 vs RL25).
5. Direct A8F vs N5.1 and vs RC1 (nets-only contribution) matches; 10+0.1 re-run of every 3+0.03 H1.
6. A8F blunder gates (504/515) never run on A8F.
## 4. Queue state
`n6_confirm_then_gen10.py` (confirmations) -> `n6_final_calib.py` (direct vs N5.1 + external 6 opponents for the strongest combined candidate; holds ctl9/RUNNING so Gen10 cannot start before it ends) -> Gen10 chain. Gen10 selfplay therefore starts after calibration (about 2-3 h of delay, by the owner's order of priority).
