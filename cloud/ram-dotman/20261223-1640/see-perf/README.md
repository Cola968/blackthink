# SEE Reuse paired performance validation
- MAX commit 39f631be163c849088ffe4aa9b77fdf59b7fd0fe vs codex/see-reuse-qsearch-20261223 09e10b821dccef7f7b9fe1550bcf2bda27f10be7. Source trees previously materialized through GitHub read-only. Only search.cpp, search.hpp, uci.cpp differ. Source digests in source-SHA256SUMS. Existing libraries built by ../run.sh under g++ Debian 14.2.0-19 with -std=c++20 -O3 -DNDEBUG -pthread. Same flags for benchmark runners; both use tested common nnue_testutil.hpp without production modification. No GitHub writes.
- Hardware visible: AMD EPYC 9V45 96-Core Processor, AVX2, 9 logical CPUs available; taskset core 2 only, serial sequential runs, no competing job started by experiment. Shared host scheduling/frequency remains uncontrollable; this is not dedicated hardware nor time-control certification.
- One cold Search object, 16 MiB private TT reset per FEN, one thread, identical BadCaptOrder=2; default other parameters. Exact 150000 nodes/position. 12 fresh legal FENs independently generated using python-chess 1.11.2, random.Random seed 2026122305, 12,14,...34 plies, sorted UCI legal moves randomly sampled, no game-over/duplicates. No holdout/training sources or opponent games used; random positions not representative of champion workload; current sealed inventory not available to establish absolute disjointness.
- Both classical and identical synthetic A3 H512 (scheme 1; seed 2026122304; nontrained deterministic random NNUE, file SHA-256 9ea6bc0e3534a09505dc95902ab62389f24314e669a3e410864efb0e63b2aa43). No actual champion weights, no strength claim. Synthetic network created by same fixture method as test_nnue_mirror.cpp; no file/weights uploaded.
- One warm-up batch each arm, then 7 matched repeated batches alternating arm order. Each batch contains 12 searches ×150000 nodes. Compare exact score, best move, depth, principal variation and nodes per FEN every repeat. Record steady-clock search time excluding setup, allocation and output. Opt-in diagnostic SEE-reuse hit count measured separately, disabled for all timing comparisons. Activation parity compared to baseline.
- Median of paired NPS ratios, not ratio of unrelated medians. Approximate percentile-bootstrap interval 100000 pair resamples, seed 2026122306; only 7 repeated pairs from same workload, captures run noise not workload distribution. Values are descriptive.

| Evaluation | Median paired NPS delta | Approx. bootstrap 95% | SEE reuse hits / 1.8M nodes |
|---|---:|---:|---:|
| Classical | -5.092% | [-17.853%, +3.154%] | 564,620 |
| Synthetic A3 H512 | +5.755% | [-7.662%, +11.880%] | 1,443,169 |

All 168 measured matched searches passed exact search-tree result parity, plus 24 activation comparisons. Timing totals: 50.4M measured nodes (two modes × 7 pairs × 2 arms × 1.8M), plus 7.2M warm-up and 3.6M diagnostic nodes =61.2M total; wall campaign 44.238s. No clear speed gain because both intervals span zero. Do not start time-controlled games or recommend release. A controlled longer repeat on stable dedicated hardware with identical actual champion weights, ideally recording thread CPU time alongside wall NPS, is the next appropriate test if available. A possible overhead source is zero-initializing 256 boolean slots at every qsearch (hypothesis, not measured cause).

## Replay
From bt-feature-audit:
```bash
g++ -std=c++20 -O3 -DNDEBUG -pthread -Imax/src -Imax/tests see-perf/bench.cpp max/build/libbt.a -o see-perf/max-bench
g++ -std=c++20 -O3 -DNDEBUG -pthread -Isee/src -Imax/tests -DREUSE see-perf/bench.cpp see/build/libbt.a -o see-perf/reuse-bench
see-perf/max-bench generate see-perf/synthetic-H512-A3.bnn
cd see-perf
(time timeout 180 bash run.sh) > run.log 2>&1
python analyze.py | tee analysis.log
```
Raw per-FEN TSVs and logs retained. No GPU or user's Windows PC used. No Elo claims or promotion.
