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
