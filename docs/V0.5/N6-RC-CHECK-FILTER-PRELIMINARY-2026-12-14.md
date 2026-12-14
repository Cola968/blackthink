# N6 independent follow-up: real-game quality and RC check-filter

No use of the owner's Windows CPU. No main / Lichess / production release changes.

## Previous external matches

112 games (104 at 10+0.1, eight at 60+0), one unscored ply-cap game. 7,454 played Blackthink moves scored using Stockfish 11 (50k screen, 500k confirmation, 2M critical confirmation). Unchanged H512 23/3748 gross, 4 practical; RC1 41/3706 gross, 8 practical. Gross means >=200cp loss; practical also excludes already clearly lost positions and moves still leaving a clearly winning evaluation. Confirmed practical cases are contained in the previous report. Raw gross and practical rates do not establish causal regression because the positions differ. RC had 14 gross misses in games it won vs two for baseline. Three of the eight RC practical misses occurred in a single won game (short-077). RC median completed-iteration nodes 171,593 vs 188,313 baseline (-8.88%), median NPS 950,767 vs 1,033,506 (-8.0%); differing positions and shared host, not a paired benchmark. The old baseline's short-019 endgame chose Ke3 on a false depth-1 mate assertion (21 nodes), while SF11 found e2e4 mate in three and the played move draw. Known qsearch TT mate fix should not be reverted.

## Candidate optimization

Base 4e362dbc7bc46daf894ace680e2f42e33888a8b1; RC source 1b665bf05f8c52f27bd58d92c457ddda4d253460 (search/position/SEE), H512 SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9.
The two RC mate-exemption lambdas previously made/unmade every move surviving the negative SEE condition. A constexpr conservative geometry filter proves only that ordinary moves cannot give check unless (i) moving from an enemy-king ray, or (ii) moving to a geometrically checking square. EP/castling/promotion always use original full test. Does not replace actual check/legality/mate tests. Assumption: legal search positions not already checking the opponent before the move.
- 25,764 positions from actual game audit + seeded random legal games.
- 733,365 legal moves, 39,834 checks, 4,080 special moves, 513,406 safe rejections, zero false negatives.
- Full 504 development positions at 25k nodes: 504/504 identical bestmove, score, depth, seldepth, node count, hashfull, PV (time/NPS excluded); independent holdout remains closed.
- Linux Release binary SHA256 15fe79a2b7ee6ec7342687d273745cf4b5534affcd86033fff5c9832b667660e. Not a speed proof or Windows validation. Patch/test sources adjacent to this document.
- Do not integrate without paired isolated time-to-depth or bench, full correctness regression (including repetition, rule50, SEE oracle, mate captures), and Windows validation. No need to rerun net training.

## New 500-game protocol

Initial 2+0.03 clock run discarded for scheduler/clock forfeits. First fixed-node runner discarded because older Weiss engines did not implement go nodes; Laser ignored limit and returned depth 1. Smoke verified fixed depth for these engines. Actual final run: 25 opening lines, each against five opponents, black/white paired for unchanged H512 baseline and optimized RC. 500 planned. BT fixed 20k nodes; Stash 27 and SF11 fixed 20k; Weiss 1.0 depth 8, Weiss 1.3 depth 6, Laser 1.3 depth 7. Both arms same network, same options (TM07=0, NodeTM=0, Threads=1, Hash=64, MoveOverhead=20); opponent settings equal within pair. This mixed fixed-search-budget diagnostic is not time SPRT or CCRL Elo, and cannot measure speed gains from tree-equivalent optimization. Any harness error, timeout, illegal move or ply cap is excluded from paired quality claim and reported separately. Use complete opening/opponent blocks.
