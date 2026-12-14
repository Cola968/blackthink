# BadCaptOrder=2 — missing official judge handoff (2026-12-15)

Read-only reanalysis of completed frozen H512-25M 25k-node screen, not a new engine search or strength result. Source: independent audit commit 650d720546abbbe117964a76bcbd85034bb94ddd, `docs/V0.5/artifacts/N6-independent-screen-25k-2026-12-14.csv` (arms base and bad_capt), same 504-FEN suite blob 745e10ef0db6925ba8cc784ba023760d68df5a18. Candidate option is BadCaptOrder=2. This was on frozen 4e362db source, H512 SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9, not RC1.

## What is actually known

- 61/504 root moves changed. Of these: 53 quiet-to-quiet (non-capture classification only; checks/promotions may occur), 4 capture-to-noncapture, 3 noncapture-to-capture, 1 capture-to-capture. Therefore do not infer direct root capture crowd-out from this screen; ordering affects descendants too.
- Original official judge: base 25/504 gross; BadCaptOrder=2 has 19 known gross, 29 unknown. On 475 rows with candidate official result: three confirmed rescues (66, 211, 318), no confirmed new gross. Three base gross positions among unknown: 149, 312, 420.
- Bound on eventual candidate official gross is 19–48/504; 0–5 additional gross among the unknown improve on 25, 6 tie, 7+ worsen. Even the best-case 19 cannot satisfy the existing <=8/504 quality gate. Do not waive it.
- Supplemental Stockfish 11: 15 → 12 gross, four saved (66, 208, 336, 420), one new (127), paired exact McNemar p=0.375; mean loss 32.55 → 30.80 cp. This is supplementary only, no official strength evidence. At 127 SF11 loss 19→170 cp, official 0→130 cp (below 150 threshold), so examine as a stress case rather than silently drop it.
- In the 797 selected real-game deeper confirmations, 55/58 practical gross errors had a quiet reference versus 599/739 others; selected suspects, game clustering, no causal or statistical claim. Quiet coverage remains a credible hypothesis, not a proven rule defect.

## Minimal next action (only on released CPU)

Use `artifacts/N6-BADCAPTORDER2-MISSING-OFFICIAL-JUDGE.csv` to score exactly the 29 previously unjudged (FEN, UCI candidate move) pairs with the original official Stockfish 19 binary SHA256 45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0, matching original engine settings, reference-cache keys and gross criteria. Reuse existing root and forced-move reference cache where valid, follow the original shallow/deep escalation and reference convention, do not mix the supplemental SF11 judge or change the official threshold. Explicitly record missing/errors rather than treating as zero. Check all FEN/move legality and no duplicate position-index pairs. No need to rerun already cached 475 rows for this frozen-source question.

If the final direction is favorable, test BadCaptOrder=2 **alone** on the exact RC1 binary and H512 with a matched RC1 default control at 25k / 12ms; verify UCI option advertised/acknowledged, use existing judge, record changed moves and gross pairs. Test holdout/SPRT only after the existing development gate requirements are met. Do not combine with RFP or LMR changes first. No production config, main, user CPU or holdout changed by this handoff.

## Avoid duplicate calibration or failed tests

Claude's 12k independent calibration (90fbf95ef3fd89352ae7acdea05fbf06922c9b58) already measured 281 vs 363 cp standard deviation and phase slopes 1.34/1.38/1.30/1.08. H512 follows teacher scale; N5.1 is compressed. H512 x0.78 achieved 19/504 at 25k and 20/504 at 12ms versus unscaled 25/24 on the matched run, still fails gate. Single RFP margin 103 yielded 25/25, not accepted. Do not repeat without a new hypothesis. Existing optional in-tree WDL branch ee16dde0de46f7524ddc371d782ab89b86417287 has 504/504 disabled parity and 120/120 SMP smoke; known 7-piece regression still blocked by table coverage. No strength claim.
