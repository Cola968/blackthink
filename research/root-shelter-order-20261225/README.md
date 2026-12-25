# RootShelterOrder (research-only, isolated compile mode)

A follow-up to loss/REPORT.md, not a general pruning modification. Full historical position from actual unsealed PGN is passed with all earlier moves. At 5k nodes both targeted Gen13 losses reproduce the historical move. Root diagnostic traces showed two quiet alternatives (g7g6, d6e7) with initial rank 19/15 respectively. Both fail low in earlier iterations and later trigger a re-search that is cut off by the node cap before completing the iteration. The root's "0" result in canceled trace is not a valid score. Existing GuardRootLMR cap1 does not recover either 5k move. No causal evidence for blanket disabling pruning.

One new narrow ordering hypothesis implemented: in a non-check unrestricted root only, when an own bishop/knight within Chebyshev2 of own king is attacked and opponent has a major, add +4096 to quiet pawn/bishop/knight moves ending in that king zone (not TT, captures, promotions or killers). Reorders only normal quiet moves; no new search reduction, evaluation, rules, or training. Compile-time off by default. Geometry activation 362/3321 existing diagnostic positions (10.9%), not general opening/random frequency.

Actual technical test from mode 0/1 using exact original source and reused verified common object files:
- Case 0 (gen13aff-s2:32:b ply27), 5k: original/off h7h6, completed depth3 (+27 cp, 767 iteration nodes); candidate g7g6, rank19→3, depth4 reduction2→0, depth4 completed −24cp at 2924 nodes. 400k forced reference favored g7g6 by +611cp, a diagnostic proxy only.
- Case 1 (gen13off-s2:82:b ply25), 5k: both c5d4. Alternative d6e7 rank15→5 but depth5 still interrupted. No fix.
- 10k, 20k, 80k: both engines choose g7g6 and d6e7 on respective fixtures. No magnitude/Elo claims.
- 24 distinct complete-history technical fixture searches: original vs compile-off byte-equal reported score/depth/nodes/PV, compile-on all legal and no changed first move. Root trace shows ordering activation. No timed measurement as machine is shared.
- Invalid UCI go perft not supported; do not claim a perft regression. Search legality/terminal smoke separate.
- On binary uses same actual unchanged Gen13 network (SHA 134fc41c...), requires explicit EvalFile path. Both built with pinned original common objects plus a separately compiled search.cpp. BUILD.sh provides standalone full source rebuild. Source patch for archive ROOT-SHELTER.patch; mode0 default off.

Next: 32 fresh unique paired openings (known local/key exclusion receipts, not sealed holdout proof), real 5k fixed-node matches, no exact duplication, no timed claims. screen.py prepared; must not launch during root-coordinated exclusive timing.

## Actual predeclared 32-pair screen
64/64 completed fixed 5,000-node games, no censored pairs, W/D/L 19/28/17, penta [1,4,21,4,2], 51.5625%; descriptive Elo-equivalent +10.86 with wide paired normal 95% interval [−37.48,+59.63]. **Inconclusive, no integration.** Replayed and verified all PGNs, 32 distinct opening EPDs and 62 full paths; paired colors not independent repeated opening. Known local digests excluded (opening-receipt.json), no sealed holdout/overall played-path independence claim. No timed test or speed claim.

Private checkout: binaries blackthink-0 (OFF) and blackthink-1 (ON), actual unchanged blackthink.bnn and UCI-PROFILE.txt are in research/root-shelter-order-20261225/. Run from that directory, select EvalFile blackthink.bnn, and use matching UCI options. Standalone branch-root rebuild: bash research/root-shelter-order-20261225/BUILD-BRANCH.sh. The rebuilt mode is chosen via macro. Research-only; native Windows executable not built.
