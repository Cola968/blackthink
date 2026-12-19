# Correction history: analysis of the existing CorrHist=1 and the new modes 2/3 (2026-12-19)

## Existing implementation (CorrHist=1, src/search.cpp)
- Keys (16384 entries each, hashed bitboards via splitmix, not Zobrist): pawn table [side to move][hash of both pawn bitboards]; non-pawn table [side to move][piece colour][hash of that colour's N,B,R,Q,K bitboards]; continuation table [last moved piece][to-square] (ply>=1); optional minor / major / cont2 tables.
- Score corrected: the static NNUE eval of the node (raw_eval). Result `base_eval = raw + correction`; it feeds stack_eval_ (improving, hindsight) and static_eval used by all pruning (RFP, razor, NMP, futility...). Not applied in check, not applied when either side has no non-pawn material.
- Application: SUM of the 4 default tables divided by (n * 256): an AVERAGE of the tables, in cp. Entries are int16 in 1/256 cp, clamp +-64 cp.
- Update (end of negamax): target = clamp(best - raw_eval, +-64); e += (target - e) * min(depth+1,16)/256 (an EMA with rate 1/16 at depth 15+), clamp. Conditions: not root-restricted, no singular exclusion, not in check, not stopped, |best| < mate bound, best move is quiet (non-capture, non-promo), and bound consistent (lower bound only if best > raw, upper bound only if best < raw). Exact bound always taken.
- Mate scores excluded in update; the correction itself is bounded (+-64 cp) so it never reaches mate range. Reset in Search::clear() (ucinewgame, EvalFile change). Tables are per Search object, so per thread, no sharing.

## Why it probably was neutral/negative on the A8F net
1. Averaging: with 4 tables the mean divides every table's signal by 4, so the correction learned by one table (the informative pawn one) is diluted by noisy ones; yet all 4 are updated with the full target, so they all learn the same residual (double counting is hidden by the average, i.e. effectively a single weak table).
2. The continuation table (piece,to) is a weak, non-positional key and its entries thrash; it adds noise.
3. The update is a pure EMA without gravity: entries in rarely visited keys keep stale values; with hash collisions on 16k slots (non-pawn tables keyed by whole piece sets, very high cardinality) many keys share slots.
4. The NNUE (h512, trained on search-labelled data) already encodes pawn structure and material very well; the residual best-raw is mostly search noise (tactics), not systematic structure error. A learned correction then mostly injects noise into pruning margins (RFP/futility are tuned for the uncorrected eval).
5. Correction also shifts stack_eval_ (improving flag), changing LMR/pruning behaviour beyond the intended eval refinement.
6. Short test games (low depth) give few updates per key, so the signal cannot overcome noise. This is a hypothesis; no measurement was done here.

## New modes (opt-in; modes 0 and 1 are byte-identical to before, verified)
- CorrHist=2: pawn-structure only (own table corr2_pawn_[stm][pawn hash]), weight 3/4.
- CorrHist=3: pawn (2/3) + non-pawn white (1/3) + non-pawn black (1/3); with CorrMinor=1 additionally a minor-piece table (1/4).
- No continuation table, tables separate from mode 1. Weighted SUM instead of average, final clamp +-48 cp. Update clamp +-48, EMA rate depth-weighted (<=1/16), plus gravity term v -= v*|v|/(limit*16), entry clamp +-64 cp (int16-safe). Same update conditions as mode 1 (quiet best move, not in check, no exclusion, non-mate, bound pointing the right way, non-pawn material on both sides).
- Reset in Search::clear(); per-thread tables (no data race); NNUE untouched (only the returned eval is shifted).

## Test
tests/test_corrhist_default.py OLD NEW NET [depth]: depth 8, 12 FENs, 1 thread: defaults and CorrHist=1 identical in bestmove/score/nodes (12/12 each). Modes 2/3 smoke: no mate-range scores.
