# N6 speed pipeline — separate experiment, no release
Parent f67e6ed (wide BT-A2). No Windows process, active A0/B0 training, SPRT,
frozen teacher or existing data modified. No Elo claim and no label-quality
relaxation. Keep the active campaign on its pinned revision.

## Native fixed-node labels
The same blackthink binary accepts:
`blackthink label-batch NET 40000 16 fresh` or `retain`.
Input strictly increasing TSV IDs and full FENs, output ID, UCI score
(cp or mate), completed depth, bestmove, actual search nodes. Calls the same
Search::run without the UCI thread and info formatting per search. Default
search options only, no game history or tablebase integration beyond the built
binary; network required. It does not replace existing teachers without
separate parity. The fresh policy is deliberately different from a retained
TT campaign; do not combine fresh and retained labels and claim bit parity.

Run fresh-mode block pipeline only on the free machine, after owner approval:
```
python tools/n6_label_blocks.py --engine PATH --net PATH --input OWN_SELECTED_FENS.tsv --out NEW_DIR --workers 12 --block 500 --nodes 40000 --hash 16 --execute --exclusive-cpu-confirmed
```
Input FENs must come from the already deduplicated and excluded training-only
selection; full FEN plus stable selection_index. SHA-bound config, bounded
dynamic queue, immutable receipt per verified block, Windows rename retry,
timeout per block, variable worker count on resume. The manifest binds
teacher/net/input hashes and TT policy. Resume rejects corruption. A
crash before a receipt recomputes only that uncommitted block. Use a fresh
directory for any changed teacher, nodes, hash, input or block size. The
owner.lock requires explicit process-liveness checking after a crash.
Outputs are raw quarantine results, not BTDATA packs: filter mate/outliers
and certify provenance, split, score/WDL and holdout exclusions before use.

### Local Linux results (synthetic untrained BT-A2, 1T)
UCI vs same binary direct: score type/value, depth and bestmove parity:
- 40k retain: 100/100, 2.413 -> 2.389 s (~1% faster).
- 40k fresh: 100/100, 2.848 -> 2.174 s (~31% higher throughput).
- 4k retain: 300/300, 0.690 -> 0.614 s (~12% higher throughput).
- 4k fresh: 300/300, 0.934 -> 0.774 s (~21% higher throughput).
Single short run per configuration, not Ryzen performance. Direct overhead
reduction does not reduce required nodes. At long budgets the real search
dominates. Four-worker fresh block run: 103 rows, receipt validation PASS;
resume with two workers: 103 verified, zero newly computed. Invalid IDs
and FEN rejection tested. Existing frozen N5 labels must not be relabeled
or migrated just for speed.

## Trainer and Q3
- Skip unused classical material/PST/bishop-pair computation for pure NNUE;
  residual mode and public decoder default preserve legacy behavior.
- Cache exact QAT grid across validation batches (no optimizer mutation);
  recompute every training step as before. Windows checkpoint replacement
  gets bounded retries. No loss or optimizer change.
- Optional `--resident-chunk-shuffle` with CUDA and `--stream-chunk-rows`
  keeps raw uint8 training records on GPU, only transfers row IDs per batch.
  Conservative memory admission: pack <=25% free VRAM, >=2 GiB remaining.
  2.25M raw records ~=72 MB, 25M ~=800 MB. This is separate run config.
  Stream order and resume rederive exactly the same IDs.
  Original-vs-new raw batch comparison: 2,998,272 rows exact across 3 epochs.
  Local synthetic sampling-only benchmark (4 epochs): 0.226 s old gather,
  0.052 s index generation (~4.3x for this CPU stage only). No CUDA
  training throughput claim: GPU gather/model compute not included.
- Integer Q3 reference limits gather temporaries to ~128 MiB at every width.
  Optional `nnue_export.py --fast-validation` combines the four validation
  scans into one: plain/quantized evaluation reused, grid computed once.
  Default old metrics path available; existing output thresholds unchanged.
- Local NumPy stream/gate tests PASS; Python syntax PASS. PyTorch unavailable
  in this environment. Actual CPU/CUDA gradient, QAT and metric parity and
  GPU throughput must pass on owner host before selecting fast export:
```
python tests/test_n6_fast_training.py
python tests/test_n6_fast_training.py --cuda --exclusive-cpu-confirmed --owner-approved-gpu
```

## Faster quality screens
Optional `n6_quality_gate.py --cache-judge`: same-run raw score query memoization
keyed by full FEN, nodes, root move. One pinned Stockfish judge with fresh
game per miss and identical settings. Both 25k and 12ms keep independent
engine searches and the original escalation and gross-error rules. No shared
persistent cache, no holdout leakage, no changed judge budgets. Test pinned
judge repeatability on owner host first; feature default off. Cache reports
hits/misses. Two synthetic cache tests and nine quality gate tests PASS.

## Schedule on owner host
After active A0/B0: train with fixed data and same recipe, test speed path
parity and measure measured rows/sec (not estimates), then use it only if
faster. Run quality suite first and only credible candidates into time-SPRT.
Do not parallelize time-based matches with training or selfplay; deterministic
node-budget relabeling workers may use dynamic queues with CPU exclusively.
Use 10-25M own teacher labels for larger widths. No unsafe lower search budget,
uncontrolled compiler flags, shortened acceptance, release tag or live start.
