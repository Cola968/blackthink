# AG03 ClaimDraw independently verified against unchanged 36-position suite

Scope EVAL_ONLY, 20k and100k fixed nodes per arm, 36 x2 budgets x2 toggles =144
cold single-thread Hash64 UCI searches on exact candidate executable
37305d74b9eb7ca3619cc1a617784e96264d5d3791665c6244eb1b3bd5024dbe;
same G3-E04 network, same binary ClaimDraw=0/1. Immutable suite manifest
a37c86e4face25f83bdfedb8894fa795c1ad13f4018f579837094a80bbded4c4.
No training, code modification, live games, bot/Champion change.

All 144 legal bestmoves/PV, 144 completed score alignments. OFF reproduces
72/72 original G3 exact bestmove, cp, depth, nodes, alignment and PV.

| bare-board TB WDL / root claim type | OFF reached third 20k/100k | ON reached third 20k/100k |
|---|---:|---:|
| -2 prospective | 6/6 / 6/6 | 1/6 / 1/6 |
| -2 current | 6/6 / 6/6 | 2/6 / 3/6 |
| 0 prospective | 3/6 / 3/6 | 0/6 / 0/6 |
| 0 current | 4/6 / 4/6 | 1/6 / 1/6 |
| +2 prospective | 0/6 / 0/6 | 0/6 / 0/6 |
| +2 current | 0/6 / 0/6 | 0/6 / 0/6 |

For all theoretical-loss roots (both types and budgets), OFF cp=0 and ON
cp<0. Both arms preserve bare-board WDL+2 in all 12 winning roots at both
budgets. In WDL0 current cases, ON preserves bare-board WDL0 6/6 versus
OFF5/6, but the OFF exception reaches third occurrence (immediate draw
under Lichess bot source model, not an actual loss). WDL0 prospective
all preserve bare-board WDL0 in both arms. No independent Elo conclusion;
same six roots per category repeated at two budgets, not independent samples.

Interpretation: AG03 ClaimDraw ON treats nonroot optional claim as an action
for player to move, rather than automatically drawing all reached third
occurrences. This matches the FIDE distinction in descendant search: a
winning opponent at a repeated child may decline the optional draw. Root
UCI still emits legal move only; a losing claimant needs host's verified
FIDE current/intended-move claim action **before** continuation. Negative
root scores can represent continuation without claiming, not proof search
forgot rule. In Lichess source model bot games automatic reached third and
50 draw regardless of opposing player preference, so ON's search assumption
does not match host. For prospective losing positions, turning ON materially
reduces choice of immediate drawing move. Current-third roots already
terminal under Lichess rules, so those rows are FIDE diagnostics, not
actual bot turns. Keep OFF default, no live deployment; future FIDE host and
Lichess mode must be validated separately, not merged into one assumption.

Measured aggregate cold UCI play wall (engine launch/config excluded,
remaining protocol overhead included) actual node counts:
* 20k OFF 676,607 nodes/3.190s =212,112 NPS; ON703,816 /3.744s=188,003
  NPS (-11.4%); 33/36 OFF and35/36 ON exact budgets.
* 100k OFF2,938,737 nodes/4.359s=674,187 NPS; ON3,503,816 /7.856s=446,009
  NPS (-33.8%); 26/36 OFF and35/36 ON exact budgets, early completion
  differs. Not isolated engine-speed benchmark; no assumed Elo gain.
* 144 searches end-to-end22.95s, CPU7 existing free cloud only.

Full source / logs / actual node counts / legal PV and TB references archived.
1,193 exact EVAL orbit keys hash
52d27ec6e690634abb84fc10b7f2f52e67297c5ea9452f71ac41400cf2e85bc8,
550 additional compared with previous3,151. Add to protection union before
any later training. All current production untouched.
