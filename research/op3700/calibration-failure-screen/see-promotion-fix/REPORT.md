# OP3700 promotion-recapture SEE bug: test-first surgical correction

EVAL_ONLY isolated source/compiled candidate; no main, Claude branch, live
production, training, timed match or Champion change. CPU7 bound only.
Exact original frozen G3 source 3c6515c8 and H768 E04 network. Original
see.cpp SHA b7c04a4dbd6f694f38ab9d8ce5eab65172b405576db009ae554cbcf1f67cbbde.
Candidate patch SHA2baf40838ed91aa6321a82a7dc75496849706b3472f95802451db1ba20f186db;
binary SHA11b4ce0416d849d5b41d340e0888a9f19c30b930ab1ed0b519e0eae1a64d2142.
Same-build baseline SHA51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f,
stats-only binary SHAafa3d1e2fd0ebf33037271546f7691a58973b778e9170edafac95c8fc90224b9.
Build from same frozen unmodified other source using:
g++ -std=c++20 -O3 -DNDEBUG -march=x86-64-v3 -pthread position.cpp movegen.cpp eval.cpp search.cpp see.cpp tt.cpp uci.cpp nnue.cpp sha256.cpp evaluator.cpp main.cpp -o BINARY
Stats build substitutes separate see-stats.cpp and is excluded from NPS A/B.

## Test-first and source scope
Exact #325 child after White promotion g7g8q, Black c8g8 capture of queen,
White h7xg8 promotion to queen; no further target recapture. Black target
exchange 950−500−850 = −400cp using own engine piece values. Original
see_value gives impossible −20000 lower-bound sentinel. Root SEE fallback
trigger: target back rank and a different pawn of promotion color can
geometrically recapture on that square. Standard fast selective SEE kept
unchanged for all nontrigger moves (including non-trigger en passant).
Rare specific fallback computes legal all-target-capture minimax, all
promotion pieces including underpromotions, optional stop convention
even in check (static target exchange, not total game-tree outcome).
Each recursive target capture reduces occupied piece count by one, so
finite depth. Actual legal move generation after each make/unmake handles
x-rays, pins, king safety, explicit promotions; pruning when immediate
gain <= current max is safe since next player may decline. Initial gain
<threshold likewise safe. Copy caller board before exchange, verify caller
FEN/full hash/pawn/minor unchanged. Old ordinary SEE is LVA approximation
with partial legality assumptions, not an exact legal all-capture minimax;
do not globally replace/discard it based on differing definitions.

Independent python-chess legal exchange oracle frozen904 cases
SHA c42750523c1c75c6036ca6332b3369146ee9a227bbec9bd66f34b11b65f596fb:
242 possible promotion-recapture cases incl mirrored325, random composed
legal positions; 659 nontrigger random ordinary captures and 3 pinned,
king and EP controls. Old 94/242 numeric mismatch, candidate0/242.
All662 nontrigger outputs unchanged. Direct C++ 41,019 threshold checks
across242 trigger cases: baseline4137 false negatives,0 false positives,
0 observed nonmonotone; candidate0/0/0, exact values all correct. Nonmonotone
not proven in old grid; baseline simply wrongly rejects even permissive
threshold. Caller state unchanged every direct check. Source tests are
not proof full general SEE correctness; separate broad audit planned.

## Fixed-case causal evidence (not Elo)
Same-build baseline exactly reproduces prior White root, Black child.
At #325 full history, White root free BASE versus FIX:
20k +873 g7g8q → -174 h7h8r;
200k +889 g7g8q → -556 h7h8q;
1M +997 h7h8q → -635 g7g8q.
Forced actual g7g8q BASE +842/+918/+979 → FIX -530/-628/-707.
After exact White promotion, Black root free c8g8 +554/+585/+641 BASE,
FIX +554/+585/+651; forced c8g8 +542/+642/+660 → +542/+642/+680.
After actual capture White200k -581 both. Strong evidence SEE defect
caused the anomalously optimistic search score under this controlled
fixed case; not proof actual historic game optimal move or Elo.
Full 86 query run (22.16M nodes,32.07s); actual nodes, legal PV, score
alignment documented; no timed match.

## Representative fixed-node performance
20 frozen calibration diagnostic positions (8 passer losses,4 passer
draws,8 queen-quiet losses), intentionally difficult not random universe.
Same-build cold 200k exact each, alternated arm order, Threads1/Hash64:
BASE4M/5.602s=714,036 aggregate NPS, FIX4M/5.951s=672,206 (-5.86%),
paired median ratio0.9706/geometric0.9541.6/20 move or score changes.
Under concurrent production and cold protocol overhead this is noisy;
optimization warranted, not isolated definitive NPS and no Elo evidence.
Separate instrument stats parity20/20; synchronous repeated exact stats
queries fully captured thread counts, 5,962,454 calls,9608 triggers
(0.16114%) in selected difficult cohort. Stats binary not used to measure
NPS. Counter receipt SHA5aa03278949dafe82be66f30e96657df28c54e3b168580d5f70faa82325e78d5.

Potential next optimization not implemented: generate only legal target
attackers via attack masks, explicit promotion variants/king safety and
make/unmake, compare bit-for-bit independent legal oracle and current
fallback for every trigger, retain safe rare-trigger guard. Do not blanket
disable pruning or replace ordinary SEE. Broad audit and paired game
strength validation must precede deployment/adoption.

## EVAL-only protection
2559 exact oracle case root and legal swap trajectory orbits +
719 actual root/child/PV keys, combined3275 unique exact keys SHA
07baf3517ce653913d070c1b26d148e379d120c40c91d3191adac1c43e4e5bca.
All new keys must join protected prospective gate and historical snapshot
crossjoin before any training. No data release, relabel or promotion.
