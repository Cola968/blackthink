# AdaptiveAspiration: bounded classical paired screen
## Setup
- Exact MAX-source isolated prototype under ../adaptive-aspiration; same compiled lib/binary for both arms. Only `adaptive_aspiration=0/1` differs; both have diagnostics enabled. No NNUE net, no weights, no champion. No claim about performance of production MAX. Single thread, 16 MiB hash per side initialized per game.
- Generate 16 distinct openings using MT19937-64 seed 2026122302, 8 plies from startpos; uniformly draw from sorted legal quiet pawn/minor moves, excluding checking moves, captures and promotions. Both colors for each opening. No known opening book, training file or holdout input. Accidental overlap with inaccessible sealed inventories not checked. Random openings are not a representative sample of production positions.
- 5,000 nodes per move, 240 post-opening ply cap, no time control, no evaluation adjudication. Draw claims on threefold/50 move, stalemate/insufficient material; natural mate. Any capped game remains unknown (*).
- Activity instrumentation parses built-in `info string adaptive-asp` for aspiration iterations, widened window, fail-low/high attempts and failed-attempt nodes. Adjusted count is initial window width != configured base, not an Elo signal.
- Replay every move and termination via independent python-chess 1.11.2 installed in existing blackthink-audit/.deps. No node budget overruns, invalid moves or invalid outcomes.

## Measured result
32 games, 16 pairs, 13 W / 6 D / 13 L (=50%). 26 mate, 3 fifty-move draws, 2 repetition draws, 1 insufficient material, zero unfinished. Paired score bin counts for two-game candidate score 0/0.5/1/1.5/2 = [1,3,8,3,1]. Percentile bootstrap (100,000 pair resamples, seed 2026122303): 39.0625–60.9375%. Approximate pair-level t interval 37.13–62.87%. Small sample, no demonstrated superiority/inferiority; no conversion to Elo or promotion.
Total 3,893 legal played moves verified. Candidate nodes 9,615,333, control nodes 9,608,015. Wall 8.976s, ~2.142M nodes/s pooled with diagnostics and game overhead; shared Cloud CPU throughput not exclusive NPS performance comparison.
Candidate 2,101 adjusted of 5,073 aspiration iterations, adjusted in 32/32 games. Control 0 adjusted of 5,089. Candidate completed failed attempts 288 fail-low +399 fail-high =687; control 366+399=765. Failed-attempt nodes 411,705 vs445,904 (~7.67% fewer candidate) descriptive, differing trajectories and positions confound causal comparison. No time-based test performed.

## Reproduce from bt-feature-audit
```bash
g++ -std=c++20 -O3 -DNDEBUG -pthread -Iadaptive-aspiration/src -DFEAT_ASPIRATION aspiration-screen/paired.cpp adaptive-aspiration/build/libbt.a -o aspiration-screen/screen
(time timeout 150 aspiration-screen/screen aspiration-screen/asp 16 5000 240) >aspiration-screen/run.log 2>&1
PYTHONPATH=/workspace/scratch/972cfbcc380e/blackthink-audit/.deps python aspiration-screen/validate.py aspiration-screen/asp
```
Artifacts: asp.games.tsv, asp.moves.tsv, validation.log, run.log, paired.cpp, validate.py, SHA256SUMS. No branch writes, no GPU use, no local-PC use.
