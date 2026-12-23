# TTQuietHist fixed-node screen (not production Elo confirmation)

One candidate, predeclared 64 opening pairs / 128 games; fixed 5,000 visited nodes per move, 300 post-opening ply cap, 16 MiB hash per side, one search thread. Both arms share the same exact MAX-derived library, compiler flags and classical evaluator (no champion weights); treatment alone sets TTQuietHist=1; both turn on aggregate diagnostics. MAX-option subset is explicit in paired.cpp; production recipe not independently authenticated. Each side keeps its own TT and history only during its current game. Eight-ply random quiet pawn/minor openings sampled with fixed seed 2026122319, no training or holdout file source. Zero exact FEN overlap with earlier three screen files; sealed historical inventory inaccessible. These random starts are a plumbing/research screen, not representative competitive openings. Games ended via natural mates/draw rules; capped results are unknown, not adjudicated.

128 games completed to natural result or cap, 47 wins, 30 draws, 46 losses, 5 caps. Candidate score bounds 48.4375–52.34375%; 64-pair conservative percentile bootstrap 95% interval 41.796875–58.984375% (100,000 pair resamples, seed 2026122320; lower/upper separately assign all missing points as losses/wins). No confirmed Elo gain. Exploratory and subject to opening-distribution and evaluator limitations. 17,609 moves and all outcomes independently replayed with python-chess 1.11.2; zero budget overruns. Candidate 2,373,924 actual history rewards over 126/128 games, controls zero. Fixed-node total measured wall 42.193 s, no exclusive NPS test performed. Logs, source and raw games private only; no training use.

Reproduction from bt-feature-audit:
```bash
g++ -std=c++20 -O3 -DNDEBUG -pthread -Itt-quiet-history/src tt-screen/paired.cpp tt-quiet-history/build/libbt.a -o tt-screen/screen
(time timeout 180 tt-screen/screen tt-screen/tt 64 5000 300) >tt-screen/run.log 2>&1
PYTHONPATH=/workspace/scratch/972cfbcc380e/blackthink-audit/.deps python tt-screen/validate.py tt-screen/tt
```
