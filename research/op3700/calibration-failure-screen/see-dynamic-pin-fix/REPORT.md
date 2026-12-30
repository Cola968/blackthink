# OP3700 dynamic SEE pin correction and optimized selective implementation

Scope isolated research-only candidate, no main/Claude branch/live production,
training, timed match or Champion promotion. On top of promotion-recapture
fallback (binary SHA11b4ce0416d849d5b41d340e0888a9f19c30b930ab1ed0b519e0eae1a64d2142).
Same G3-E04 H768 net, compiler flags as prior.

Independent AG03 30 legal fixtures source SHA
f952720a183102faba4069a1981b389442d64144e733dbbe793d7565efb91104;
plus two mirrored candidate threshold-crossing controls. Current promotion
candidate's six remaining small-fixture errors:
- Newly exposed opponent pin e4d5, exact legal SEE +100, old 0 (and mirror).
- Newly exposed own pin e4d5, exact 0, old +100 (and mirror).
- EP removal new pin e5d6, exact +100, old 0 (and mirror).
Pinned origin may become pinned only after previous swap captures or EP
remove blockers, so original cached pins are insufficient.

## Candidate1
Source diff dynamic-pin.patch SHA
730f0f575a5e6aeb01063abfcbcb74e8218a8748d3e0ebd1308263f008a98818;
binary SHA777213a4b17b75c3f1dbf9b3dc2ca385f5f7a335f1b1c1ac536c794c53d7639a.
Recompute potential pin exposure on current simulated occupancy after
removing candidate origin, target remains occupied and stale original
target identity excluded from opposing slider masks. Preserve standard
LVA SEE and king attacked-square behavior, no promotion fallback change.

## Candidate2 optimized (recommended research version)
Source diff from candidate1 dynamic-pin-opt.patch SHA
5f09b49e28c36c4b6034082f398da9c3547f02361ed8d45c6434778cedea2781.
Binary SHA70d3571df33aa274886417cf03fba94d831c99f04943f27d78a720989c7d2db9.
Check only considered LVA candidate in order; one aligned orthogonal or
diagonal attack query using king-target geometry, not both. Require
opposing slider beyond origin via between[king][pinner], so no unrelated
pre-existing check on opposite ray treated as a newly exposed origin pin.
Target occupancy remains blocking, stale target piece identity excluded.
Pin is dynamic origin-exposure correction, not full check/evasion SEE
model. King recapture behavior unchanged (pinned piece still attacks king
square by chess rules). Preserve promotion exact recursion unchanged.
Potential further promotion optimization (not implemented) generate only
target attackers and explicit promotion alternatives, validate with legal_after
and independent legal oracle; current full tactical generator correct but
rare overhead.

## Correctness
32 legal values: old 6 mismatch → candidate1 0 → candidate2 0.
5,412 grid thresholds before20 false negatives/10 false positives→0/0 on
both, no observed nonmonotone, caller state preserved.
Previous904 fixtures all numeric values identical both dynamic candidates
to promotion version, including 242 exact promotion-recapture cases and
662 ordinary control moves. Optimized promotion threshold regression
41,019 checks remains 0 FN/FP,0 value mismatches.

Independent broad CPU8 audit by root (separate source and receipt):
on actual frozen20,002 sample dynamic candidate corrects additional g3f3
0→−850; zero worse/new, six residual. Optimized raw output identical to
current dynamic SHA8d64bd5b44232beaf7786037568aed5cdad0372948c225a3e0dec610c41cdf6d,
receipt4ad354b491b768f6030ebbafff393d7fa3acf393c6630c48659fc7d3a12432c2.
AG03 independent audit identified remaining six correlated positions in
two actual games as off-target discovered slider check recapture illegality,
not LVA-vs-all-capture choice. This extension has not been implemented;
separate source/CPU7 grant required. Ordinary SEE intentionally models
target exchange rather than full off-target checking sequence. Do not copy
foreign code or mix with Opus QsChk caller policy.

## Fixed node performance (not match or isolated speed guarantee)
Same predeclared20 protected calibration positions x200k x3 arms; all60
legal and score aligned,12M exact nodes,25.64s cold wall. Latin rotated
arm ordering. Same network, source except justified SEE changes.
PROMO 516,007 NPS aggregate, DYN 490,983 (-4.85%), OPT538,613 (+4.38%).
Matched position ratio PROMO→DYN median .9662/geometric .9566;
PROMO→OPT median .9965/geometric1.0124; DYN→OPT median1.0256/geometric1.0584.
Changes in search tree make these conditional throughput results, not
pure runtime comparisons, no Elo gain. DYN vs OPT 18/20 exact search
parity, two same legal bestmove but cp/depth difference #105 b4b5
+6→+15 (depth16→17), #401 f5f4 -175→-176 (depth17). Broad actual SEE
sample outputs identical; these two search-tree differences expected
from scope-correct origin ray test beyond broad sample, not proof gain.
OPT is preferable research candidate pending root review and independent
paired game strength tests. No timed tests run.

EVAL-only union533 exact roots/legal swap-path/PV orbits SHA
6e202d2f35b0917dcd40f9261934bb3d4770510225ab6eb4bba062a3e8d17d51.
All new keys must join protected prospective gate/recrossjoin before training.
Full raw UCI logs, exact sources/patches, test fixture evidence, compiled
candidate binaries and reports privately archived. CPU7 released.
