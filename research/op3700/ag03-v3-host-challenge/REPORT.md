# AG03 v3 host-rule mode2 independent frozen36 challenge

EVAL_ONLY; exact binary d8cb405cdf43aae335f2ec33141ef2b6e2898d64e427c80225de8aad16696f3f,
same H768 G3-E04 network and same 36 frozen prior manifest
a37c86e4face25f83bdfedb8894fa795c1ad13f4018f579837094a80bbded4c4.
Single-thread Hash64 cold fixed 20k/100k x ClaimDraw=0/2 x36 =144 searches,
21.15s observed wall. 144 legal moves and PV, 143 score-completed aligned;
one ON20k winning query score/PV not aligned (actual legal best move still
preserved WDL+2); do not use that label for training. OFF 72/72 exact original
G3 move, score, nodes, completed depth, alignment and PV.

| bare-board TB WDL/type | OFF reached third 20k/100k | host2 reached third 20k/100k |
|---|---:|---:|
| -2 prospective | 6/6 / 6/6 | 6/6 / 6/6 |
| -2 current | 6/6 / 6/6 | 6/6 / 6/6 |
| 0 prospective | 3/6 / 3/6 | 3/6 / 3/6 |
| 0 current | 4/6 / 4/6 | 4/6 / 4/6 |
| +2 prospective | 0/6 / 0/6 | 0/6 / 0/6 |
| +2 current | 0/6 / 0/6 | 0/6 / 0/6 |

All 12 theoretical-loss roots return cp0 in both budgets and arms; all 12
winning roots preserve theoretical WDL+2 and avoid repeating move in both.
One WDL0 current case selected bare-board losing move but reached third
occurrence, an actual source-model instant draw. V2 optional FIDE mode1 had
prospective-loss only1/6 and negative CP all six; v3 host2 restores baseline
6/6 and CP0. Host2 tested source semantics only, no actual Lichess deployment.
Current already reached threefold should be terminal before UCI request under
bot source model. FIDE optional claim remains a separate host action; no new
UCI protocol claim command. No Elo inference.

Additional forced actual UCI queries: a1a2 at 99 halfmove reaches 100,
OFF and2 each cp0/254 actual nodes/depth127; f7g7 delivers mate at halfmove100,
OFF/2 each cp31999/254 nodes/depth127. Independently exact legal board
mate precedence verified. Four actual queries PASS. No live bot API call.

## Performance (not an isolated NPS benchmark)
20k: OFF676,607 actual nodes/3.232s=209,356 NPS; host2 684,070/3.211s=213,033
(+1.8%), early exits differ. Equal exact-budget pairs n33 median NPS ratio .903,
geometric .962.
100k: OFF2,938,737/4.617s=636,493; host2 3,328,843/6.399s=520,223
(-18.3%), early completions differ. Exact same-budget pairs n26 median .773,
geometric .740 (-26.0%). This is meaningful caution; host2 not cleared on
speed and no game-strength gain demonstrated. Retain OFF pending optimized
performance and appropriate fresh tests.

All 824 exact EVAL orbit keys (187 new relative to prior3151 and1193)
SHA e0b47c9bd065a421237f2877936747d909e6eec7edcca83289cae40283af26df;
include in protection union and recheck overlap before training. Full raw
UCI logs, exact per-query reports and source securely archived. CPU7 only,
zero cost, no live bot/engine/data changes.
