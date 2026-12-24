# N2: controlled strength diagnostics (2026-12-08)

Supplement to the frozen N2 and PCR plans; do not change the running N2 job.
No new training or strength result is claimed here. SEEQ stays the release
baseline. Use the finished, verified N2 pack and exact binary/network hashes.

1. Compare classical and exported NNUE on a common held-out set independently
   labelled by the same own engine at a deeper node budget (8,000+). Report
   common-target MSE, MAE, sign, scale and colour parity, not loss across
   different WDL objectives. Search scores and WDL use the documented
   perspective and the WDL fraction convention (0 = score only).
2. Supplement the time-control matches with paired games at 5,000 nodes per
   move. Keep the same binaries, 1 thread, hash, openings, ponder off and
   network options; 100–200 pairs. No simultaneous time-based measurement.
   A node match removes chess clocks, not differences in search-tree size,
   search behaviour or the cost of a node. Results are relative and separate
   from each time control. A timeout/crash/illegal move aborts the run.
3. Train same-data, same-initialization QAT variants WDL 0%, 10%, 25% after
   N2 completes. Freeze seeds, schedule, optimizer, split and selection
   policy; replicate the strongest candidate with a fresh seed and openings.
4. Native C++ datagen: first benchmark time spent in actual search versus
   UCI/process/serialization overhead. Preserve the validated JSONL/BTDATA
   contract, deterministic seed per game, both colours, legal moves, final
   WDL, node counts, resume and provenance. Compare byte-level or semantic
   agreement to the current generator on shared deterministic games, then
   report accepted unique rows/s, CPU seconds, wall time, memory and errors.
   Keep PCR and native throughput as separate experiments.
5. Scale verified data in stages to 5, 10 and 20 million unique network-key
   positions only after the data/export gates and learning curve support it.
   A stronger net must pass independent match gates before adoption or
   training data generation as a new champion. No fixed Elo promise.

## Example (replace paths with exact frozen assets)

```sh
python tools/sprt.py --candidate /path/to/nnue_engine --baseline /path/to/seeq \
  --cand-opt EvalFile=/path/to/N2.bnn --cand-opt Hash=128 --base-opt Hash=128 \
  --nodes 5000 --openings tools/openings/balanced_8ply_confirm.txt \
  --concurrency 3 --max-pairs 100 --no-sprt-stop --elo0 0 --elo1 10 \
  --state n2-nodes5000.jsonl --pgn n2-nodes5000.pgn
```

Do not reuse an existing timed-match state; the harness rejects mixing fixed
node limits or timed/fixed-node records. Record exact command, binary/network
and opening SHA-256 separately; the existing resume format does not bind
all options or file hashes. PGNs carry `NodeLimit`, `TimeControl` is `-`.

Tests: two new tests (mock and actual UCI game pair with resume, incompatible
mode rejected); 11 existing statistical/state unit tests pass, long prior
kill/resume timed-game test not re-run in this isolated short check.

References: Superpawn training history (developer-reported, not a prediction)
https://github.com/johnwbyrd/superpawn/blob/main/doc/training.md ; Sapling
developer's original data discussion https://talkchess.com/viewtopic.php?t=84811 .
