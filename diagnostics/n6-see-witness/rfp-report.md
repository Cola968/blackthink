# Additional independent N6 RFP witnesses — 2026-12-15

This is a distinct investigation from the confirmed SEE guard in parent e7c310cb109a840e597a1840655d54629ac3d0fa. H512 exact same network and RC1 search. RFP callback only bypasses an exact (position key, depth, alpha, beta) cutoff. **No production default changes.**

Across 4085 forced-root runs (442: 1676; 466: 2409), tested every distinct reached cutoff on original search base and every reached cutoff on all-off search using one-site inclusion/exclusion. Target scores use original completed depths. Selected excerpts include exact FEN/key/window. Full raw files can be regenerated with tools/n6_rfp_witness.cpp (same compile as parent). Hashes:
- rfp442-forced-runs.tsv 6d1eb704abc70f1c843bfdb82f5353067e0f4c0728e088e467d816102915041f
- rfp442-forced-events.tsv dd966222958f73c30f6d45ed0dadfd8d0de29631cb1bedb44126e950b00b69dd
- rfp466-forced-runs.tsv 46b491baa566b4351cdcdc643f728080d186f7297b620487608131b9aea6f5b7
- rfp466-forced-events.tsv 8a827aac2c530b641ad0877049a41402ee80396ee6f79607cac6b60a1f51395c

## Proven window errors

1. Case 442, forced old c5c4 depth9. Base -53 vs all RFP off -112. Site key 8772470019493313985 (FEN 6B1/7p/4nkpP/8/2p3K1/P7/1P6/8 b - - 7 52), depth1, alpha -34, beta -33, static +56, returns -24 (fail high). Isolated cold exact-FEN control with RFP off returns -110 (fail low); wide-window value -112. Skip only this cutoff at original forced root: score -79. Restore only this site under global RFP-off: score returns to -53. The separate site 4748085746715401887 changes root score to -112 when skipped, but direct control still fails high (+10 vs beta -50); do NOT label that second site an unsound cutoff from this evidence.
2. Case 466, forced reference e7d8 depth7. Base -159 vs all RFP off -125; old f6d4 -142 in same completed depth from parent. Site key 14069650537209971260 (FEN 2kqb2r/5p2/1n1p1Np1/2pBb1Qp/p1P1P3/P3N2P/5PP1/1R4K1 w - - 18 42), depth1 alpha 158 beta 159 static +346, RFP return +266. Cold control RFP off +157 (fail low), wide-window -55. Suppress this single site in forced root: -135 (now ranks reference above old -142 at same depth). This is not a proven free-root 25k fix.

Both local windows are genuine fail-high/fail-low flips under the same network and exact positions; cold replay differs from original TT/history context, but targeted root interventions demonstrate mechanism relevance. See rfp-local-h512.txt and selected event data. No claim that all RFP events are wrong.

## Threat guard

After a counterfactual pass, in 442b the opponent Bxh7 wins +100 SEE vs RFP slack 9 and static surplus over beta 89. In 466c, Bxf6 or Qxf6 wins +310 SEE vs slack 107 and full static surplus 187. Thus the usual RFP score margin ignores an immediate winning opponent capture. New experimental option `GuardRFPThreat` 0=off, 1=skip depth-one RFP if post-pass legal tactical SEE gain exceeds cutoff slack, 2=skip if it exceeds entire static surplus over beta. It never uses the null-pass position as a value; it only requires ordinary search to verify. Both use exact legal move generation. No training or blanket disabling. The local mode1 control reproduces the no-RFP fail-low in the two witnesses while preserving other checked fail-high sites.

Mode1 full 504 screen, 25k, 1 thread:
- H256 baseline 18, known gross 17, 29 unknown, 42 moves changed; confirmed rescue 20, new gross 149.
- H512 baseline 24, known gross 20, 13 unknown, 53 moves changed; confirmed rescues 138,180,302,318; confirmed new gross 182,336. 41 distinct FEN/move pairs unresolved. **Reject mode1 as release candidate for now**; too many altered outcomes and new gross errors.
- Strict mode2 screen is a separate trial. No official SF19 results or SPRT yet. Neither guard should be merged automatically. Compare 12ms, independent holdout, speed/strength only after official adjudication.

Also attached to this successor branch: standard search test (all passed) and UCI smoke log for parent SEE guard (binary SHA256 66a8e20dd6abefed1db5d083d46f6a16142c5fa878d7567fd446d3e857ea1a2f), confirming both nets select d8c8 only when GuardQSEEKingDeflection=1.

Mode2 (strict full static surplus), same 504:
- Both precise local witnesses reproduce the RFP-off fail-low in the actual null windows (see rfp-local-strict-h512.txt mode4); earlier valid cutoffs remain correct side.
- H256: 34 changed moves; 16 known gross, 22 unknown; rescues 20,324; new gross 149.
- H512: 44 changed moves; 20 known gross, 12 unknown; rescues 138,180,318; new gross 182.
- 34 distinct unknown official pairs. Range 16–38 and 20–32. Still no clean non-regression proof and no release. Also the case 251 qSEE rescue must be tested separately (do NOT blend changes without one-factor validation). Mode2 is not a solution to the entire N6 quality issue.
