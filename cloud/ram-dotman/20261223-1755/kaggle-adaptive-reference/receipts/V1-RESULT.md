# Adaptive Teacher A–E fresh reference — version 1 (2026-12-23)
Kaggle private version: https://www.kaggle.com/code/maxsedel/blackthink-private-adaptive-teacher-reference?scriptVersionId=387038594 
UI successful, 253.3 s (internal elapsed 231.246988 s); output exactly one file BT-ADAPTIVE-REFERENCE.json (14.02 kB). Aggregate values independently transcribed from the rendered notebook output. No download receipt; do not claim file hash. Source 723c1744992f3df3c0a618033aadab7ba8546b12, pinned manifest 495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855, direct probe source 7bc935b14456a64aac139380bf5793c81ee66aded8b9d26e283b552a92b4f9b9, compiled probe 5b0ba6a8ba902de3779537f09869991ef0b50a2d73499c9dd9c87c4688b2c2e8. Eight probe UCI smoke matches. Seed 2026122391. 1200 games validated (1198 native + 2 fallback), one position per game sampled: 1024. Two drawn candidates excluded for prior network symmetry; zero selected overlap with accessible prior packs/reserve (not a historical sealed holdout coverage claim). No output of reference rows; TRAIN_AUTHORIZATION=false.

## Paired performance against same teacher 200k reference
All 1024 valid; 103 reference mate values, hence 921 common finite CP; 516 meet strict common admission filter. True scores in chess are not known; this measures search stability, not playing strength.
| Arm | MAE common CP | RMSE common CP | strict MAE | bestmove disagreements (1024) | class±50 disagreements | sign disagreements |
|---|---:|---:|---:|---:|---:|---:|
| A original 4k native with game context |77.7123|176.6300|36.0950|391|61|45|
| B 10k uniform |68.2106|159.5892|31.1667|352|50|44|
| C 40k uniform |41.4995|111.4130|20.3081|210|33|36|
| D adaptive |63.6808|146.9646|31.4864|328|50|47|
| E random phase-stratified same *nominal* caps |67.8122|170.6181|32.6085|358|48|47|

D−E paired mean absolute error delta −4.1314 cp [−10.4289, +1.8132] (921 bootstrap, not statistically confirmed). Excluding either arm at same 200k reference cap n=868, delta −9.8283 [−16.1025, −3.7016] descriptive, not actual-budget matched. Reference itself is approximate, not ground truth. Native A protocol differs from fresh B–E (warm game search state).

## Actual node accounting
| Arm | actual nodes incl scout | nominal | wall s |
|---|---:|---:|---:|
| B |9,922,510|10,240,000|2.563|
| C |39,224,792|40,960,000|8.759|
| D |16,243,503|26,240,000|4.224|
| E |24,753,378|26,240,000|6.068|
| 200k reference |194,540,017|204,800,000|42.024|
A actual per sample unavailable, nominal 4,096,000; cannot claim matched cost to A. Scout shared but fully counted separately 2,508,309 actual nodes/1.049 s. D upgrades 13,735,194; E upgrades 22,245,069. Zero overcap all requests. Same nominal caps: 448×2500, 320×10000, 192×40000, 64×200000; D −8,509,875 actual nodes, −34.38%. **Not exact actual-compute matched.** Early resolution and adaptive allocation may account for gap. Next independent experiment: random allocation constrained by measured actual D budget, no reference-dependent tuning. Need same budget including scout, preregister tolerance and report residual mismatch, never fill with dummy compute.

## Prior study sample selection
Old 128: 200k-alone strict accepted72; removed 13 mate/missing,16 outside cp filter,27 tactical bestmove outside filter. Common valid across arms 67, not same as 72. Bias to quiet/finite positions. New corpus phase: 336 openings, 398 middlegames, 290 endgames. All reference scores valid, but strict acceptance only 561/1024: opening226, middle212, endgame123 (phase acceptance ~67.3%,53.3%,42.4%). Reasons 128 check,63 large score,63 mate,209 tactical bestmove. Common strict 516. Report finite + mate/class metrics and not only strict quiet positions.

Decision: deeper teachers reduce deviation from same-engine reference strongly. Adaptive efficiency signal promising; exact actual-matched confirmatory test required, no Elo proof, no training or production acceptance. No historical holdout accessed; existing candidate packs remain quarantined pending coverage.
