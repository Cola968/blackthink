# Fixed-node evaluation speed (2026-12-10)

Base: research/sprt-iteration-speed at 9d15cbc. No live run touched.
Opt-in --fast-node-uci uses a direct UCI subprocess, drops unused search
info lines, keeps persistent engines, sends the complete move history and
uses identical fixed-node limits. It uses the same PositionAdjudicator,
actual draw rules, PGN builder, paired SPRT and durable JSONL format. A
transport-specific state marker prevents switching an existing match.
Blackthink only, explicit EvalFile with confirmed load, single thread,
no Syzygy/book/ponder, no clock games. Engine errors and timeouts fail.
Default remains the original python-chess UCI transport.

## Measured real-game parity

On the isolated Linux sandbox with V11+verified N3, one thread and 1 MiB
hash, 6 opening pairs each, 3 interleaved AB/BA trials per node budget.
Every complete recorded pair (including full PGN and adjudication) was
identical across arms for all trials. 72 paired games per arm total,
not 72 independent distinct games: the same opening sets were repeated.

| Nodes | Median standard | Median fast | speed ratio |
|---:|---:|---:|---:|
| 1,000 | 1.802 s | 1.264 s | 1.426x |
| 4,000 | 2.829 s | 2.388 s | 1.185x |

6 tests passed (actual engine transport parity/guards and five existing
incremental adjudication tests). No absolute Elo, N4, Windows or 100k
node throughput claim; at long searches the UCI fraction shrinks.
The raw timing report is included. This patch reduces harness overhead,
not search effort. No changes to bounds or games in flight.

Reproduce in an exclusive-resource window:
```sh
python tools/bench_fast_node_uci.py --engine <own-engine> --net <own-net> --openings <own-openings> --out <new-dir> --pairs 6 --repeats 3 --nodes 1000 4000 100000
```
Only adopt after Windows N4 full-state parity and repeated wall-time
improvement. Time-control SPRT and external calibration keep the current
validated clock runner; never claim speed at unchanged Elo from this
transport pilot alone.

## Additional 100k-node pilot

Two pairs, one AB trial: 17.052 s standard vs 17.235 s fast (0.989x), exact full state/PGN parity. No speed gain at this budget; do not adopt for long fixed-node matches based on this measurement. Raw file: FAST-NODE-100K-RAW.json.
