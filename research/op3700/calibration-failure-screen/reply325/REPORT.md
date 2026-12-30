# OP3700 #325 promotion capture reply: exact SEE defect

All 6 planned cold child queries complete; exact own G3-E04 H768, full
standard history after White g7g8q, 2,440,000 actual nodes,3.20s, legal
bestmoves and PV, all6 score/move aligned. EVAL_ONLY, no code changes.

| Budget | Black free best | forced c8g8 |
|---|---|---|
| 20k | c8g8 +554 | c8g8 +542 |
| 200k | c8g8 +585 | c8g8 +642 |
| 1M | c8g8 +641 | c8g8 +660 |

All PVs after capture h7g8q a2a1q. Contrasts original White root forced
g7g8q +842/+918/+979 and actual-after-capture White200k -581.
When Black is root, the expected strong reply is found, not illegal
or unrecognized. Restricted and free search tree values differ slightly.
This is search consistency evidence, not proof objective outcome.

Existing own UCI SEE diagnostic:
- pre-promotion NNUE−442/classical−387 White, SEE g7g8q/h7h8q each+400.
- after promotion NNUE−698/classical−429 Black, SEE c8g8 **−20000**.
- after capture NNUE−985/classical−562 White, SEE h7g8q+1350.
- after recapture NNUE−833/classical−761 Black.

c8g8 is a legal rook capture of a queen; only target-square reply
h7xg8 promotion to queen, no further target recapture. G3 uses values
P100,R500,Q950 (src/eval.hpp SHA239360ac0289ffe681ce6eafc3a35938f224971c4c484223546f2402389ee50a).
Exact static swap score Black = 950−500−(950−100) = **−400**, not −20000.
Opponent may choose to stop exchanging but the promoting capture is best
for target-square material. This exact finite-magnitude counterexample
proves an implementation bug in SEE threshold handling, not a bug in the
legal chess move generator, nor proof a SEE fix alone improves Elo.

Frozen src/see.cpp SHA b7c04a4dbd6f694f38ab9d8ce5eab65172b405576db009ae554cbcf1f67cbbde:
Before exchange loop balance=on_target-(gain-threshold). For very
permissive threshold e.g. -20000 this is already hugely negative.
Existing code suppresses normal early acceptance when an opposing pawn
can promote by recapture; loop then flips result 1→0, changes balance,
finds no next attacker and returns false. Therefore even arbitrarily
permissive threshold fails for the simple legal promotion recapture.
see_value binary search returns its lower bound -20000.

Search.cpp SHA8f05125c664ee637434298465e522b6ab5a864a6e1a69b024f6f2c5cb8a0ec9f:
MovePicker line181 puts rejected captures into bad stage, drops them in
tactical-only mode; nonroot shallow-pruning line519 also filters captures
by see_ge(pos,m,-SeeCapt*depth-hist/64). This makes a false extreme SEE
particularly hazardous; exact route of omitted c8g8 not yet instrumented.
Correct negative SEE (-400) might still be pruned at shallow thresholds;
therefore causal strength gain remains to test.

## One bounded hypothesis (NOT implemented)
Promotion-aware conservative threshold early acceptance: account for
opponent's maximal promotion increment (Q−P) before deciding whether
current margin remains safely nonnegative. Preserve regular paths.
Candidate reasoning for the exact counterexample: original balance
R−Q+threshold; plus promotion increment Q−P gives R−P+threshold;
when <=0, even promoting capture leaves first-mover acceptable exchange.
Do not declare generalized fix without independently comparing legal
target-square minimax exchange reference including underpromotions,
pins, king recaptures, subsequent captures and monotonic threshold tests.
First regression exact c8g8 should return -400 (all threshold<=-400 true)
and verify existing simple promotions/recapture semantics; then
A/B same-search fixed case root/child and fresh disjoint promotion suite,
speed and paired game strength. No blanket pruning disable or foreign code.

Exact 91 EVAL orbit keys hash
ba9dcceddc5092940a59cccbd6c2cfdcd84687ce122b5df5ecca3051a03bb832.
All raw actual UCI logs/static diagnostics/receipt and source archived.
No further query after agreed bound; CPU7 released.
