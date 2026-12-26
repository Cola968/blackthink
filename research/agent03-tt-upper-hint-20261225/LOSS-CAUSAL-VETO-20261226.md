# AG03 – narrow high-value search modification evidence check (READ_ONLY / NO PATCH)
Independent actual preserved Gen13 loss/feature evidence, one-CPU static audit during root E128 heavy lease. No actual engine execution, source changes, candidate, new game or training.

## Exact baseline and scope
Existing recovered A018 original release binary SHA d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b; own Gen13 c0 SHA134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96, exact local UCI profile SHA c633a40b4d47373f2331cf5b863aad8ed5c2c774530b9ce4f72e9226f21bbc0c; source pin 39f631be163c849088ffe4aa9b77fdf59b7fd0fe. Existing E023 prior seven-suite actual regression scope (perft/search/uci/n6_correctness/nnue_kb/nnue_mirror/tt_halfmove) and actual E024 timed result independently reviewed in d22f7b321d2cef9fd930fe26e85005851ce15339. Not fresh build approval: E103 full 12-suite baseline still FAIL, no waiver. Claude NodeTM/LmrCutoffCnt untouched.

## Actual causal discrimination
Historical selected loss cohort, same binary/net/profile, 48 losses/96 deep probes; actual source-state hashes pinned in meta. 17 ≥100cp or mate-class sentinel events across16 games. Only 3/17 cold 5k moves reproduce historical played move, 6/17 already select 80k choice, all three NMP/LMR/TT diagnostic default-toggle alternatives produce same shallow move in7/17. This is selected diagnostic evidence, not frequency/prevalence, objective truth or reproduced game TT/timing state. UCI last-completed iteration nodes are not total actual nodes. Independently legally replayed 72 full recorded PVs from six 400k adjudication FENs (12 per event); no new search.

| Case | Played / 5k cold / 80k / 400k unrestricted | Same forced alternate 400k gap | Disposition |
|---|---|---:|---|
| b500ra-s1:39:w ply34 | a3c2/a3c2/a4b5/a4b5 |83cp|Original 136cp did not persist ≥100; no mechanism identification|
| b500ra-s2:319:w ply166 |d4c3/d4c4/d4c4/d4c4|0 class gap|Both forced lost mate at 400k, no positive causal lead|
| gen13aff-s1:584:b ply57 |f8d6/a8c8/a8c8/f8e7|927cp|Cold 5k already selects good a8c8 and all three existing diagnostic toggles also a8c8; historical in-game state not reproduced, no new search ordering intervention established|
| gen13aff-s2:32:b ply27 |h7h6/h7h6/g7g6/g7g6|611cp|RootShelterOrder actual technical fix on this fixture already tried; 32 fresh pairs64 games19W28D17L +10.86[-37.48,+59.63], inconclusive. Do not retry.|
| gen13off-s1:716:b ply97 |a3a2/a1a2/a1d1/a1d1|1082cp|Cold 5k did not reproduce played move, own prior narrow rook-race horizon verification already tested (Q to normal extra ply selectively); no root-choice gain, 16 synthetic pairs32 games4W24D4L, neutral; don't scale or repeat passed-pawn LMR.|
| gen13off-s2:82:b ply25 |c5d4/c5d4/d6e7/c6d4|166cp (new alt181cp)|Actual 5k trace refutes straightforward capture order/reduction or blanket root LMR explanation, see below.|

### Exact source trace disqualifies a tempting capture-order hypothesis
At case off-s2:82, depth5 root aspiration [-99,-49], c5d4 rank1, SEE≥0, no reduction, first/final depth4, completed upper -101 (366 reported subtree nodes); c6d4 rank2, SEE≥0, no reduction, first/final depth4, completed upper -111 (96). Alternative d6e7 rank15 (quiet bishop move) first depth2, reduction2, final depth4, two re-searches, 1647 nodes, printed result0 lower **interrupted, not a valid score**. Last completed root depth4, cp−74, PV c5d4 f3d4 c6d4 d1d4, 2646 last reported nodes. Exact source search.cpp lines715–776 excludes captures from LMR (quiet condition) and confirms late quiet reduced fail-high at normal depth. GuardRootLMR cap1 prior did not recover either diagnostic move. Prior RootShelter promoted d6e7 rank15→5 but still did not complete depth5 at 5k, and actual broad screen inconclusive. Thus enhancing capture order or reducing capture LMR is not justified by these data (both candidate captures already first/second and unreduced), and reworking interrupted iteration allowance would duplicate prior partial-root/NodeTM work or change tested budget assumptions. Full-window root score difference not observed at cap; don't accept trace0.

AG06 independent partial-root prior 96 selected cases found only two candidates: 400k one already hopeless (g8c8−5364 vs old d7e8 mate−4), and h7h6→c6b4 only41cp (−676/−635). No plausible independent high-value partial-root implementation on this evidence. Actual 24-game E013 timed loss/draw technical sample (288 shallow,48 deep,4 400k) only retained≥100cp case hopeless rook material −6196 vs−5693, both arms agree; no mechanism. Existing prior TTUpperHint, QuietAttackContext, QTTKeepDeep synthetic tests alone cannot substitute natural activation or bypass E103.

## Exact raw evidence pins
- loss/run1/meta.json b52b5a83bc55ce3598f78176a8a04d3b28efbd1349ca75e911c0e1fa74db39cb
- deep.jsonl 88888d7c3cbd00887c4c3abaeb8b1a16fcd11949e168d488b378b379c7f6c071
- positions.jsonl 2df53d4aba3a7791a646efeebbbdc680cc2df57130b1a7522338fa2f58485b98
- CONFIRM400K.json 56e45ada553abcea4e306ffe52cc77378e24227b1fcbd28f9446d849ddccc7dd
- SUMMARY.json 869ea36b0b641da0ad2339333ebe38952735d1bfa9973fd399adcc111da0102a
- AG06 partial root RESULT 4e15aaa135c92df32b992b6dda18f57bfbdda79064f671102d61b949deee275c, CONFIRM400K dd87f378cc343b4c44dfd9c2cc9016a62d9a5c5fc2bfcacd4d2526e78452f77c
- E013 timed loss audit REPORT dd130757efe018cdbcae8e2f6794633fc83532b740c55b577da40379139cd264
- RootShelter actual report06a7064b604138b198ba3ed7e6c20f6a9784e903a79946fdb8262f46127b93e2; actual root trace fe32b17200a4627cbad99d56905130f6b8618e72ff2f48e7a2169dbc17f4dd01, rootguard trace cc790e3982c5fa9444019b1caf94d7882df0eadb6bb94c6785c07052a44555a3
- RookRace report deed347e1a81f6c038445e7cc60fd35779ed67a5305179d7c03e65dd80e146f4, existing actual 4 regression tests + dedicated guard (not full 12), archive-only.

**Decision: reject a new speculative patch.** All retained meaningful case signals are already resolved diagnostically by the existing binary or have already motivated prior negative/inconclusive selective experiments, and no new candidate has an identified actual causal activation and predicted independent TC gain. A fresh implementation or another paired expensive match based on these facts would be parameter lottery; do not generate code for its own sake. This report does not lower owner gates or substitute previous smaller regression suite for E103. No new branch/source patch, no build, no games, no Champion/main changes.
