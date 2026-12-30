# OP3700 optional SEE off-target discovered-check correction

Isolated candidate atop optimized dynamic-pin + promotion-recapture fix.
Scope EVAL_ONLY, no main/Claude branch/live alteration, training, timed
matches or promotion. Binary SHA2ec5b58d70077210bfa50c08bf1d79fd248de841d901c76ecf21024b3140896a,
patch SHAebbd6b7673631d1d594ae3bf3b8095dad70bdf0c743674208c0e1feb9b14e6c9.
Reference prior optimized dynamic binary SHA70d3571df33aa274886417cf03fba94d831c99f04943f27d78a720989c7d2db9.
Same frozen source/network/build flags, source change only SEE.
Previous two corrections independently archived, optional extension not adopted.

Confirmed remaining six actual SEE numeric discrepancies from frozen
20,002 sample (two correlated games). Prior legal minimax and legal LVA
reference agree for these; off-target slider check discovered after
swap origin leaves, nonking recapture on target cannot resolve it.
Track initial removed origin and EP victim, then subsequent swap origins.
Lazily cache only geometric between-king-and-opposing-offtarget-slider
necessary guard square mask per side, not current pins/checks. If removed
origins intersect guard, verify visibility on actual simulated occupancy;
exclude stale original target piece identity from opposing slider masks;
target remains occupied so it still blocks a ray. Visible off-target
slider check filters nonking target recapture, king capture remains
possible if raw enemy attack mask after king origin removal permits it;
pinned defenders still count in attacked-square rule. Direct target
checking piece is excluded because capturing it can resolve that check.
Do not globally replace ordinary approximate LVA SEE with all-legal
target minimax. No caller/Quiescence changes or broad pruning disables.

## Independent targeted fixtures and thresholds
Actual six residual + vertical/color mirrors and independent 12 controls
(new discovered check, direct target-on-ray check, no-discovery, EP newly
pinned, legal king capture and pinned guard, both colors): total24.
Before14 numeric mismatches → after0/24. All7 affected cases/mirrors
correct, remaining control values unchanged. Threshold grid4074:
58 FN/50 FP →0/0; no observed nonmonotone; caller FEN and key unchanged.
Prior32 AG03+dynamic exact unchanged; prior904 legal oracle sample four
previous nontrigger discrepancies corrected, no new/worsened; all242
promotion trigger exact. Broad frozen20k rerun independently assigned
to root CPU8, not assumed by this report.

## Fixed node diagnostic, not timed game strength
20 existing protected roots x2 arms fixed200k, alternating order, 40/40
legal and completed score aligned,8M actual nodes13.94s. OPT baseline
631,122 aggregate NPS, discovery candidate639,726 (+1.36%); paired
median+2.10%, geometric+0.73%. No material speed penalty observed in this
small cold run under concurrent production. Search tree changes:18/20
move or score changes, only1/20 exact full move/cp/depth/PV parity.
Hence not isolated speed comparison, no estimated Elo gain, no match
claim. Candidate can be considered for root-reviewed paired Elo after
exact broad independent gate; no production adoption yet.

All 653 exact EVAL root/legal target-swap/PV keys hash
3848b5538fd7b5672fd0853478c30335387b55f5c3f1743687198fff6d80d69b.
Add to protected prospective union and historical/live recrossjoin before
training. Full raw UCI logs, exact fixtures/oracle, direct threshold data,
source diff, independent binary, and fixed query outputs archived privately.
CPU7 bounded grant completed and released.
