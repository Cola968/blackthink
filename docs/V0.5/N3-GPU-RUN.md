# N3 — training on the owner's RTX 4070 (preparation; nothing here is started without the owner's go-ahead)

Status 2026-12-08: preparation. A 0.77 M-row pilot kit exists on branch `claude/n3-data-pilot` (`data/n3-pilot/`, optional early ablation); the final 5 M pack does not exist yet (generation running, see `docs/handover/V0.5-STRENGTH-HANDOVER.md`). No GPU process was started by Claude; the
cloud VM has no GPU. All tools are plain Python + PyTorch (as used for N2); `tools/n3_train.py` refuses the GPU without `--owner-approved-gpu`.

## What is prepared
| item | file |
|---|---|
| frozen training+export wrapper (hash-bound inputs, plan mode by default) | `tools/n3_train.py` |
| recipe files + run script for the one-factor grid | `tools/n3_make_recipes.py` (grid = `tools/n3_ablate.py` ARMS) |
| portable pack transfer through git (parts < 100 MB, hash manifest) | `tools/n3_pack_split.py` |
| warm start from N2 (weights only, fresh optimizer) | `tools/nnue_train.py --init-checkpoint` (checks arch/hidden/QAT/residual) |
| CPU reference runs of the same grid at reduced scale (cloud) | `tools/n3_ablate.py` |

## Inputs (all hash-checked before any training step)
- **Pack** (`BTDATA1`, mixed N2-teacher / classical, 20 % old): delivered as parts on a `claude/n3-data-*` branch; `python tools/n3_pack_split.py join --parts <dir> --out <pack>` verifies part hashes, archive hash, pack manifest hash and runs `nnue_pack.py verify`.
- **Init checkpoint**: Codex' `train-n2-qat/best_checkpoint.pt` (N2, from archive 07 of `codex/n2-data-2026-12-08`), SHA-256 is bound in each recipe.
- **Engine** for the Q2 cross-check: any Blackthink build with `EvalFile` and the `eval` command (the Windows release binary of the N2 report works); recipes made with `--engine-sha256 skip` do not bind it.

## Steps on the Windows machine (PowerShell; one GPU process at a time; resumable — rerun the same command)
```powershell
git fetch origin claude/n3-integration
git worktree add ..\bt-n3 origin/claude/n3-integration ; cd ..\bt-n3
python tools\n3_pack_split.py join --parts <PARTS_DIR> --out <PACK>
python tools\n3_make_recipes.py --pack <PACK> --init-checkpoint <N2_best_checkpoint.pt> --engine <blackthink.exe> --engine-sha256 skip --out recipes --shell ps1 --arms base lr3e-4 ep40
python tools\n3_train.py --recipe recipes\N3-base.json --pack <PACK> --init-checkpoint <N2_best_checkpoint.pt> --out runs\N3-base --engine <blackthink.exe> --device cuda --owner-approved-gpu          # plan only, prints the 3 commands
python tools\n3_train.py ... --execute                                                                                                                                                       # trains + exports + Q1-Q3 v2
```
Each run ends with `runs\<name>\n3-run-report.json` (net SHA-256, best-checkpoint SHA-256, config SHA-256, export report with FID/Q2). Send back: `n3-run-report.json`, `<name>.bnn`, `metrics.jsonl`, `config.json`
(commit them to a `codex/…` or `claude/n3-gpu-results-*` branch; the net file is 0.2 MB). Do not edit the recipes; a different recipe gets a different name and is written down first.

## Acceptance (done by Claude on the cloud, not on the GPU machine)
Q1–Q3 v2 are recomputed from the returned net and the pack (`nnue_export.py`/`n2_compat.py` parity on 3,000 positions); strength only by `sprt.py` (N3-PLAN §6). A net that fails
Q3-FID or the engine parity is rejected whatever its MSE.

## Timing expectation (not a promise)
N2 trained on RTX 4070 in 58.5 s for 1.0 M rows × 40 epochs (N2 report); 4.5 M rows × 40 epochs is therefore of the order of 5 min per arm, a three-arm grid well under an hour (including data load).
