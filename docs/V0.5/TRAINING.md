# V0.5 data and training runbook (own pipeline; Codex tools are reused unchanged)

Contract: `docs/V0.5/CONTRACT.md`. Reviews/licences: `PIPELINE-REVIEW.md`, `LICENSES.md`. Everything below is deterministic and restart-safe;
every stage writes a manifest with SHA-256 hashes. **No GPU run without the owner's explicit go-ahead.** Numbers are measurements on the cloud VM
(`docs/test-logs/v0.5/wp5-6/`), not promises.

```text
# 0. environment (once; PyTorch is only needed for training/export; python-chess for the data tools)
python -m venv venv && venv/bin/pip install torch numpy chess            # on the owner's PC choose the CUDA build of torch

# 1. self-play data with a FROZEN, accepted engine (parallel driver around Codex's generator; resumable, byte-compatible)
python tools/nnue_datagen.py --engine ENGINE --source-commit <40-hex> --out data/run1 --games 20000 --workers 4 --nodes 2000 --sample-every 1
# 2. filter / split by game / de-duplicate / shard (Codex exporter, unchanged), then audit
python tools/nnue_data.py export --source data/run1 --out data/set1 --validation-percent 10 --shards 16
python tools/nnue_data.py verify --dataset data/set1
# 2b. optional teacher labels from a deeper Blackthink search (self-distillation; external teachers are OFF, see LICENSES.md)
python tools/nnue_rescore.py rescore --source data/set1 --out data/set1-teacher --teacher ENGINE --teacher-source "<commit>" --teacher-license "own code" --nodes 20000
# 3. binary pack (BTDATA1); train/validation split is inherited, never changed; verify checks for game leakage
python tools/nnue_pack.py pack --dataset data/set1 --out data/pack1            # add --teacher data/set1-teacher for teacher labels
python tools/nnue_pack.py verify --pack data/pack1
# 4. train (CPU shown; rerun the same command to resume after any interruption)
python tools/nnue_train.py --pack data/pack1 --out runs/h128-a --hidden 128 --epochs 20 --batch 16384 --lr 1e-3
#    GPU (RTX 4070): add  --device cuda --owner-approved-gpu   ONLY after the owner's go-ahead; the data is moved to the GPU (32 bytes per position, so on the order of 200M positions fit next to the model in 12 GB). **The CUDA path is untested: this cloud VM has no GPU**; the first GPU run must start with a short smoke run and a CPU-vs-GPU loss comparison
# 5. export: BTNN file + float-vs-quantised report + bit-exact Python-reference-vs-engine cross-check
python tools/nnue_export.py --run runs/h128-a --pack data/pack1 --out nets/h128-a.bnn --report nets/h128-a.report.json --engine build/blackthink
# 6. play: setoption name EvalFile value nets/h128-a.bnn   (empty value = classical); strength only via tools/sprt.py against the accepted V0.4 build
```

What is guaranteed (tests in `tests/test_nnue_train.py`): `decode` of BTDATA equals Codex's independent feature oracle; a killed and resumed run is bit-identical to an uninterrupted one
(CPU); the same run twice gives identical weights; changing configuration/pack/torch version rejects resume; weights stay within ±1.98 so the quantised file always satisfies the loader bounds;
the exporter refuses violating weights; the Python integer reference equals the C++ engine on random nets (H up to 512, maximum magnitudes) and on every exported net; train and validation
share no game and no position (exporter + `nnue_pack verify`); validation loss is computed on the validation split only.

Measured on this cloud VM (4 vCPU Xeon 2.1 GHz, no GPU):
- datagen, 2000 nodes, 4 workers: 60 games in 14.6 s with `--sample-every 1` = 6,883 sampled positions, 4,282 kept after the exporter's filters (62 %) -> about 1.0 M kept positions per hour.
  With the default `--sample-every 4`, 3 workers: 1,746 sampled / 1,062 kept in 19.5 s. Throughput at scale (long runs, disk, replay validation) is **not yet measured**.
- CPU training (`train_throughput_cpu.txt`): H=128, batch 16384: 229 ms/step = 71.7 k positions/s; H=256: 51.8 k positions/s. GPU numbers: not measured (no GPU here).
- Filters on the smoke data: tactical best move 20 %, in check 11 %, mate/large score 8 %, duplicates 1 %.

Not done on purpose: no real training run, no net, no Elo claim. Net #1 needs (a) the independently accepted V0.4 engine as frozen data generator, (b) the owner's decision on data volume and GPU use.
