# Adaptive Teacher A–E, actual-work matched fresh reference V2
2026-12-23, private Kaggle notebook version 387054095 (https://www.kaggle.com/code/maxsedel/blackthink-private-adaptive-teacher-reference?scriptVersionId=387054095). Successful 673.3 seconds (internal636.3886). Aggregate only; no individual positions/labels output and train_authorization=false. This receipt was transcribed from the rendered aggregate result, not a byte-identical download.

Source commit 723c1744992f3df3c0a618033aadab7ba8546b12, pinned original manifest 495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855, probe source7bc935b14456a64aac139380bf5793c81ee66aded8b9d26e283b552a92b4f9b9, compiled5b0ba6a8ba902de3779537f09869991ef0b50a2d73499c9dd9c87c4688b2c2e8; 8 UCI smoke tests. Native teacher e7f44b16e293ec4d8854d9accbc9cfd3b9374a13786d9a6e70e971569730dcd2. Seed2026122397; 1200 new validated games 1198 native +2 fallback; one/game sample1024; excluded5 prior network symmetry. V1 seed2026122391 regenerated all1200 prior source games solely for membership exclusion: 44630 sampled positions/177692 symmetry keys, prior aggregate receipt matches 1198 native,2 fallback,2 old overlap exclusions, original individual identity digest absent and fallback reproducibility caveat. 0 selected overlap with accessible prior packs/reconstructed V1; historical sealed inventory unexamined. No prior reference labels accessed. Fixed assignment digest a32ce37ce6ed28452e4a4ac69c605e75f0c32b3ddb989531ead6586dd5568400.

## Results: 1024 valid, 96 reference mates, 928 common finite CP, 540 strict
| Arm | MAE common CP | RMSE | MAE strict | bestmove disagreements (1024) | class±50 disagreements | sign disagreements |
|---|---:|---:|---:|---:|---:|---:|
| A original 4k native with game context |78.4709|194.2153|39.8148|427|65|44|
| B 10k uniform |69.3168|179.5085|34.9111|357|59|34|
| C 40k uniform |39.1972|119.6490|20.7056|194|35|17|
| D adaptive |60.8179|153.9056|32.5222|342|54|35|
| E actual budget controlled random |74.8190|189.9530|40.2037|414|60|43|

Paired MAE D−E = −14.0010775862 cp [−20.9547413793,−7.9471982759] approximate bootstrap95, n=928, ~18.71% relative reduction. Excluding either arm at same 200k reference cap n=887, delta −18.297632469 [−24.806087937,−12.276211950]. Reference is approximation to same engine's deeper search, not ground truth or Elo. A protocol includes native warm-game context and is not equivalent to fresh B-E.

## Actual compute (shared scout charged fully to D and E)
| Arm | actual nodes | nominal nodes | wall seconds |
|---|---:|---:|---:|
| B |10,033,533|10,240,000|4.5754|
| C |39,561,000|40,960,000|16.0929|
| D |17,424,192|26,240,000|8.7772|
| E |17,423,096|18,067,671|7.9182|
| 200k reference |195,945,473|204,800,000|77.9561|
Scout 2,534,197 nodes, D upgrades14,889,995, E upgrades14,888,899. Actual budget gate PASS, difference1096 nodes =0.0062905%, tolerance0.5%, no padding. All request overcaps zero. D fixed tiers 448/320/192/64 at2.5/10/40/200k; E final scout658, 1×7676,204×10k,117×40k,1×179995,43×200k. Preordered random allocation sees D total cost only; realized tier distributions differ as intended under hard actual-work constraint. Uniform40k offers better quality for more than twice D actual nodes. No claim A actual per sample.
Strict ref 591 accepted; 114 check,67 large score,56 mate,196 tactical. Phase counts 336 opening/429 middle/259 endgame; strict accept226/245/120. Previous reserve diagnostic unchanged, strict prior sample biased toward quiet/finite.

## Decision
ACCEPT as evidence of adaptive label-quality improvement at almost equal measured actual work, not a confirmed playing-strength or production-trained model advantage. Use this evidence to prepare quarantined candidate label sets (never V1/V2 references). H512-A/B (original/40k) then C adaptive and D teacher/game mix only after historical exclusion inventory, candidate quality, approved compatible checkpoint and matched independent validation gates. No promotion or main modification.
