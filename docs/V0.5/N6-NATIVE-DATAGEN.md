# DG02/DG03/DG04: native data prototype (quarantine)

Standalone experimental branch, not in N5.1. No changes to UCI search defaults.

## Native mode

`bt_selfplay --nodes 8000 --fast-nodes 8000 --random-plies 8 --sample-every 3 --eval-file NETWORK --btd-dir worker-00 --block-games 500 --split-seed 7 --validation-percent 10`

The existing stdin protocol stays intact (game index and opening UCI plies). In native mode stdout contains only index, accepted row count and winner, not a game to replay. Write `commit` on its own input line to publish the current block early. EOF also publishes the final block. Each block contains `train.btd`, `validation.btd` and `games.tsv` (index, split 0/1, winner -2 unfinished/-1 draw/0 white/1 black, accepted rows, reason). The record layout is exactly `<Q16shBBI`, fixed little endian. WDL is finalized from the terminal result, from the stored side's perspective. Unfinished games emit zero rows. No mate, out-of-range (>1000cp), missing score, in-check, capture or promotion samples. The split uses the same SHA256(seed:split:index) rule as nnue_data.py.

Persistent worker process accepts multiple blocks; the Search object still resets per game to preserve teacher semantics. One supervisor must own each worker directory and give workers disjoint IDs. Resume by reading only completed ledgers, resubmitting missing game IDs in ascending order, and passing a fresh `--start-block`. Never reuse a partial block ID. Rename retries address transient Windows sharing violations. Close+rename is process-crash transactional publication, not guaranteed durable across power failure; verify ledgers and data before resume. Native mode does not silently overwrite an existing block. No fixed 20-game restart is required by this interface. The old JSON protocol remains the default. Also fixes a 50-move claim edge case: a nonzeroing move that ends the game cannot establish a claim.

## Disk-backed exact QC

`python tools/n6_native_qc.py --root worker-00 --root worker-01 --exclude-keys exclusions.hex --seed 7 --out quarantine-pack`

Provide a complete set of 25-byte network keys as hex (occupancy+piece nibbles+side), including all opening positions and independent holdouts; generate these with the existing packer. An empty file is acceptable only for a smoke test. SQLite full-key primary keys (not hash-only, so no collision-induced drops) and a 32 MiB page cache bound process memory independent of total record count. Validation goes first, dedup is exact across splits, repeated game IDs fail, ledger counts / WDL / split / record encoding are verified, completed source blocks and outputs are SHA256-hashed. Partials ignored. Output manifest explicitly says quarantine; this is NOT the established trainer's manifest. Disk space for SQLite plus sources and output must be budgeted.

## Evidence and remaining gates

Local isolated Linux compilation and `test_n6_native_data.py` pass: known start-position bytes, side-to-move WDL/ledger checking, split, dedup/exclusions, explicit/EOF commit, resume with fresh block, refusing existing block and truncated input. Independent python-chess replay parity on representative sampled games (including repetition, claim/mate, castling, EP, and promotion) and D1-D6 against existing native/JSON generator remain mandatory before production. Windows build and interruption/lock injection, supervisor/manifest integration, external holdout exclusion extraction, 50M/500M disk-throughput test, mmap trainer and ring shuffle remain open. No production NPS or accepted positions/s claim. No N5 release change.

## DG04 trainer optimization

The existing trainer regenerated `torch.randperm(n, generator=g)` every optimizer step even though the seed depended only on epoch. Cache once per epoch; the legacy mode preserves the exact batches and resume order without changing configuration or RNG. At 22,500,158 rows and 5,492 steps this changes ~123.6 billion generated indices to ~45.0 million across two epochs (not a measured overall training speedup). Existing QAT and optimizer logic are unchanged.

Optional `--stream-chunk-rows 262144 --batch 8192` uses a hash-verified memory-mapped split and a chunk-local shuffled buffer. The epoch shuffles chunks and rows, rotates the dropped remainder, and resumes directly from the deterministic global step. Validation reads contiguous batches. This avoids copying the entire pack into VRAM or allocating a full-size shuffle index. The shuffle is deliberately different from a global random permutation; compare in its own run directory, config includes shuffle version/NumPy version. Linux NumPy smoke tests pass on shard boundaries, empty shards, coverage, out-of-order resume and corrupted shard rejection. PyTorch is unavailable in this isolated environment, so full model/optimizer bit-parity and CUDA throughput tests remain open. No Bullet compatibility or GPU acceleration claim. Do not feed quarantine manifests to the trainer.

## Independent replay and multi-worker supervisor (2026-12-13)

Implemented `tools/n6_native_supervisor.py`: fixed modulo game-ID assignment, SHA256-pinned engine/net and immutable configuration, same seeded python-chess opening selection as the established generator, one persistent process per worker, file-based stdin/stdout to avoid pipe deadlock, and a single-owner directory lock. Reopen only after verifying all committed per-worker game IDs, split, WDL, row encoding and exact file lengths. A partial block is never overwritten; only absent games are resubmitted under a fresh block ID. Worker failures retain completed blocks; only processes created by the current supervisor are terminated on failure. After a supervisor crash, do not remove its lock until all its workers have been identified and stopped. No automatic stale lock removal.

Example (only after the N5.1 release gate and CPU scheduling clearance):

```
python tools/n6_native_supervisor.py --engine build/bt_selfplay --eval-file FROZEN_TEACHER.bnn --out N6-A0-raw --workers 8 --games 100000 --nodes 40000 --fast-nodes 8000 --block-games 500 --seed 7
```

Pass approved non-default search switches explicitly with repeated `--param Name=Value`; the exact UCI search-parameter lookup rejects unsupported and out-of-range values. This does not import tablebase, GUI, thread, time-control, or EvalMode options. The experimental branch still needs the accepted teacher source and byte/replay parity with its own NNUE. Do not equate this classical smoke with a confirmed N5.1 teacher. Re-run the exact same command for resume (including total games and worker count). To extend a campaign, plan a new non-overlapping global ID range first; this supervisor intentionally refuses changing a run's game count.

Isolated Linux evidence: `test_n6_replay_parity.py` (python-chess 1.11.2, 48 seeded + 5 scripted + 1 truncated games, 150 nodes, classical) compared all **827** accepted 32-byte records exactly (532 train, 295 validation) and independently replayed every move, WDL, filters, split and termination. Included 71 castlings, 4 EP moves, 28 promotions, 35 mates, 18 claim-by-next-move threefolds, and 1 unfinished game. Rule-50, 75-move and insufficient-material coverage not observed in this run; full D1-D6, Windows power-loss/process-fault injection and production teacher/throughput remain mandatory. In particular this is a successful sample parity, not a proof over all possible games.

`test_n6_supervisor.py`: real two-worker run, simulate unpublished final block by moving the last committed block to its partial name in a temporary test directory, resume exactly the two missing games under a new block ID, verify byte-identical output, unchanged abandoned block, all-games no-op resume, rejection of changed seed/active owner/corrupt data. This is a simulated publication interruption, not an actual process kill. Existing native/stream tests still pass. No Windows host process started and no N5.1 change.

Additional independent sample with archived N3 NNUE (`ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e`), 350 nodes, same seed: 38 games, **643 matching records** (403 train, 240 validation), 37 castlings, 25 promotions, 1 EP, 30 mates, 7 threefold-next and 1 ply-limit. This constitutes NNUE-path smoke evidence, not the current production WDL15 teacher gate. Out-of-range `--param CorrLimit=999` rejected before starting a game. Total for both samples: 92 games, 1470 byte-identical records.
