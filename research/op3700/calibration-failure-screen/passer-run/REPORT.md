# OP3700 passer diagnostic post-switch

Exact predeclared 12-case cohort (8 reported losses,4 draws); 84/84 actual
cold searches,31,680,000 nodes,84/84 completed score/move aligned,38.72s.
Frozen own G3-E04 binary/network, full legal history, free/forced actual
20k/200k/1M; after actual reply 200k. No ablation/training or live changes.
Results EVAL_ONLY, 1338 exact observed root/child/PV orbit keys
SHA dbf0b9fb3daf344de7df9590e0ee7cd295619e5d36b8ba2d78fe4bcdaf989381.
Existing calibration games adjudicated, no objective result claim.

Case #325 exceptional: historical root +1057cp, played g7g8q, real reply
c8g8 capture, next G3 -715. Cold root free 20k/200k chose g7g8q +873/+889;
1M chose h7h8q +997; forced actual promotion +842/+918/+979 at
20k/200k/1M. All aligned. Their reported Black reply PV never c8g8:
a2a1q,c8c6,d4d3. After exact actual g7g8q c8g8 cold200k G3 chooses h7g8q
and scores -581. Forced200k→after-reply200k change -1499cp; evidence strong
root-vs-child own search inconsistency, not proof original aborted PV,
root optimal move or objective game result. G3 root historically
1,409,354 nodes; not exact reproduced timing/iterations.
All other 7 loss changes +67,+141,+8,+42,-13,-50,-11; 4 draw control
changes -21,+25,-6,+85. Single outlier, no general passer mechanism confirmed.
Free 1M historical move reused 6/8 losses and3/4 draws; no Elo conclusion.
Raw query ledger SHA d04d0140f9e9f9d2f8418aaad2a3772e931d40df7c82a401622d30554d15b14f.

Next precisely bounded independent child diagnostic: after g7g8q Black root,
free versus forced c8g8 at20/200/1000k, static SEE/NNUE/classical diagnostic
only, no ablation. Existing SEE code promotion-aware recapture: c8g8 gives up
rook to h7g8q promotion; immediate material SEE may be negative despite
long-term black a2/d4 passer counterplay. Qsearch tactical filtering/capture
futility/SEE could matter; no causal code-path claim without evidence.

Full raw UCI logs and query CSV/JSON preserved; only held evaluation roots.
