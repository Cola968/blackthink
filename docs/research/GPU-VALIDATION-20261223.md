# GPU validation request: H512 A/B runner and H768 v4 route

Status before this request: tested on CPU only. Nothing here has run on CUDA or Kaggle. All outputs are `RESEARCH_ONLY`.

Checkout: branch `claude/research-nnue-20261223` (contains the holdout manifest). Private Kaggle only, no paid resources.

## 1. Function test on the GPU (minutes)

```
pip install chess==1.11.2 pytest
BT_DEVICE=cuda python -m pytest -q tests/test_kaggle_h512_ab.py tests/test_h768v4_init.py tests/test_holdout_manifest.py tests/test_holdout_recheck.py
```

## 2. H512 A/B on real data

Inputs: BTDATA1 packs (`manifest.json` + `*.btd`). The evaluation pack needs split `validation`, the arm packs split `train`.

```
python tools/kaggle_h512_ab.py --arm original=PACK_A --arm teacher=PACK_B --eval-pack PACK_REF \
  --holdout docs/holdout/20261223 --out /kaggle/working/ab --seeds 6 7 --epochs 20 --device cuda --owner-approved-gpu
```

Rerunning the same command resumes. Keep the whole output folder: `data.json`, `packs/`, `run-*/config.json` link every trained net to its positions, which the later full re-check needs.

## 3. Please report back

`summary.json`, the last 20 lines of each `run-*.log`, GPU type, torch version, wall time per run, and any traceback. If the run's memory or disk checks stop it, send the message unchanged.

## Not covered

- Dual-GPU: the trainer uses one GPU. Two arms can run side by side as two processes with separate `--out` folders.
- Strength: a lower common validation loss is a screen, not an Elo result. Matches need the exported `.bnn` in the MAX-A2 engine (`39f631be`); widths above 512 need `claude/research-max-h1024-20261223`.
