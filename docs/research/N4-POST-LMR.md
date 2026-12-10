# Post-LMR confirmation experiment, default off
PostLMR=0 preserves earlier re-search. Mode 1 tests deeper verification when a
strong reduced fail-high exceeds alpha by 120+8*depth. Mode 2 trials one ply
shallower on marginal fail-high, but does not permit a shallow cutoff without
full confirmation. Only ordinary non-PV late quiet moves with reduction >=2,
depth >=5, sufficient non-pawn material, no check/root/exclusion/singular/mate
positions are eligible. MAX_PLY conservative cap. Both modes independent.
This is experimental selectivity, not proven correctness/strength.

Real N4 regression: start and Kiwipete depth 11, two mate positions (rook mate,
opposite bishops with promotion) depth 8, all 12 legal and mate scores preserved.
Mode 1 did not alter tested nodes. Mode 2 increased nodes 388465→389186 and
708110→710210; not a speed winner on these tests. Do not combine with other
changes or adopt without independent STC/LTC; low priority relative to confirmed
speed package. Existing Claude CorrHist/Cont4, singular, QS and MovePicker
work remains separate.
