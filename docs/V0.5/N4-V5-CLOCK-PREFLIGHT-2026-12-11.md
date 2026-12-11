# V5 clock deadline and NNUE deployment preflight (2026-12-11)

Base: released engine source `3810cd85f448fbc923d2931fe1f854218b0bdf6e`. Standalone research branch, not deployed. Local Linux g++ C++20 -O3 -march=native -pthread, real own N4 H256 sha256 `f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1`. N4b and Windows installation are not available in this environment.

## Confirmed clock bug
The old engine checked the hard deadline only every 1024 nodes and could start a fresh iteration after synchronous info output had consumed the deadline. Added root-iteration deadline check and a shorter polling interval at low budgets (64 nodes <=50 ms, 256 <=250 ms, otherwise 1024). No change to time allocation, overhead default, evaluation, pruning, node limits or training. The new regression injects a slow info consumer after depth 1: baseline FAIL (starts another iteration), candidate PASS (keeps last completed move). Search, UCI, perft, NNUE and NNUE-KB tests passed (including 0 incremental-refresh mismatches). Python preflight tests 7/7. This is not a guarantee of real-time execution under OS stalls.

10 UCI wall-time trials per budget, one tactical position, own N4, `Move Overhead=0`, measurement includes subprocess comms:

| requested ms | baseline median / max ms | candidate median / max ms |
|---:|---:|---:|
|1|0.881 / 4.092|0.929 / 1.069|
|5|5.073 / 5.902|4.930 / 5.073|
|20|20.036 / 20.732|19.699 / 19.868|
|100|99.939 / 101.005|99.873 / 100.304|

These are short local trials, not Ryzen/Windows or game results; other test builds ran during timings. At depth 8, both binaries returned e2a6, -47 cp, exactly 104820 nodes and identical PV; timed NPS differences are confounded. No Elo claim, no production activation.

## Deployment guard
`tools/n4_live_preflight.py` verifies full published binary and net SHA256 against real resolved input files, launches only an offline UCI subprocess, verifies exact NNUE load width and NNUE-only `eval`, does a depth 3 search and rechecks file hashes. It exits nonzero on any failure. No tokens, API, bot restart, or config changes. The currently running engine is NOT attested by success on a candidate path; use actual resolved configuration and existing live process logs to identify it.

```
python tools/n4_live_preflight.py --engine <absolute-exe> --engine-sha256 <trusted-full-hash> --net <absolute-bnn> --net-sha256 <trusted-full-hash> --hidden 256
python -m unittest discover -s tests -p test_n4_live_preflight.py
```
Baseline and candidate + exact N4 passed offline preflight (`g1f3`). Unit tests reject wrong hash, fallback, missing load, hybrid mode, wrong hidden width and rejection message.

## Lichess move overhead: distinguish reserve from time spent
Upstream lichess-bot `lib/engine_wrapper.py` `game_clock_time` subtracts elapsed pre-move handling + configured overhead from the current side's clock sent to UCI (clamped to >=1 ms). See https://github.com/lichess-bot-devs/lichess-bot/blob/master/lib/engine_wrapper.py and https://github.com/lichess-bot-devs/lichess-bot/blob/master/config.yml.default (default overhead 2000 ms). Verify installed version; this is NOT automatically two seconds physically spent per move. Once real remaining clock is <=2s + setup time, the engine can receive only 1 ms. The engine independently reserves 30 ms by default. Lowering the reserve unconditionally risks additional flags. Measure local setup and end-to-end move submission latency, p95/p99, use 150/300/500 ms candidates only if observed latency/jitter fits, avoid counting the same reserve twice, verify actual UCI clock inputs, no config writes or bot restart in this branch. Compare via same TC/opponent, colors, concurrency, and baseline/candidate engine; record flags, latency, depth, nodes, win/draw/loss. Avoid simultaneous CPU-heavy matches during decisive live tests. Maintain existing 3 bots + 1 human slot. The upstream first-move logic may send a fixed 10-second `movetime`, so check first move separately rather than assume it obeys normal clock allocation.

Next gate: compile static Windows candidate, run perft/search/UCI/NNUE, compare paired STC at same TC and fixed-node parity; bot restart only after active games complete. Constraints: no foreign nets/labels, no `main` edits, no production claims.
