# Independent technical smoke screening (not an Elo test)
- Base source lineages: PawnHistSearch `7b303a8e428b998b795f2d344d64f77225c114e2` and CaptureLMR `a44054adfdde90ab01ade242a54ba242d6c1a28c`, both descendants of MAX `39f631be163c849088ffe4aa9b77fdf59b7fd0fe`. Each arm is the **same binary/library** for treatment and control, toggling one search parameter. No champion weights available; both use classical evaluator. Do not compare the two feature binaries head-to-head.
- Single search thread, 16 MiB hash per side initialized anew per game, same source and feature dependency flags for both colors; histories and TT retained across moves of one game, not between games.
- PawnHist=1, PawnHistWeight=4, LmrHist=1, HistPrune=1 in both PawnHistSearch arms. CaptHist=1, BadCaptOrder=2 in both CaptureLMR arms. Other defaults identical. Not an authenticated production MAX recipe.
- Four unique starting positions generated with MT19937-64 seed 20261223, six uniformly sampled non-capture/non-promotion quiet legal moves sorted by UCI representation, from startpos; each used twice with colors exchanged. Exact same openings for the two features for convenience, never considered independent across those features. No supplied train or holdout openings were read or reused. No access to sealed holdout inventory; accidental overlap cannot be excluded. These unusual and imbalanced random openings are for plumbing checks only, not a representative opening distribution.
- 3,000 nodes per move, 240 post-opening ply limit. Natural checkmate, stalemate, threefold claim, 50-move claim and engine-defined insufficient material end a game. No score adjudication; capped games retain '*' unknown outcome. Legal move check using branch generator each move, full key recomputation, and separate replay with unmodified MAX source. Not an independent chess implementation; use python-chess/cutechess or equivalent in future confirmation.
- StagedPicker omitted because current staged branch's BadCaptOrder=2 ordering incompatibility prevents treating it as same MAX production ablation. SEE-reuse and bucket-guard are unflagged changes, not suited to this same-binary ablation. Lazy needs a real identical network and separate time-based test.
- Source: `paired.cpp`, `replay.cpp`. All positions/moves/results/budgets in TSV. From bt-feature-audit:
```bash
g++ -std=c++20 -O3 -DNDEBUG -pthread -Ipawn/src -DFEAT_PAWN screen/paired.cpp pawn/build/libbt.a -o screen/pawn-screen
g++ -std=c++20 -O3 -DNDEBUG -pthread -Icapture/src -DFEAT_CAPTURE screen/paired.cpp capture/build/libbt.a -o screen/capture-screen
screen/pawn-screen screen/pawn-repeat 4 3000 240
screen/capture-screen screen/capture-repeat 4 3000 240
g++ -std=c++20 -O2 -pthread -Imax/src screen/replay.cpp max/build/libbt.a -o screen/replay
screen/replay screen/pawn-repeat.moves.tsv
screen/replay screen/capture-repeat.moves.tsv
```
- Activity counters in *repeat.games.tsv: PawnHistSearch uses1 nonzero pawn contributions consumed by LMR, uses2 contributions consumed by history pruning; CaptureLMR uses1 visits to capture-LMR branch (does not prove positive reduction each time), uses2 always zero. Control counts should be zero. Counter sums are cumulative game counters, reset per game.
- Original run: PawnHistSearch 2W/1D/3L/2 capped, score 2.5/6 in completed games, 31.25–56.25% worst/best treatment score across all 8 games. CaptureLMR 2W/0D/4L/2 capped, completed score 2/6, 25–50% score bounds across 8 games. These bounds incorporate unknown capped results but NOT sampling error. Four pairs yield enormous sampling uncertainty; do not convert to Elo, promote or reject based on these results.
