# Running the trainer on the RTX 4070 (owner approval of 2026-12-07; one GPU process at a time)

Approval scope (owner's words): local GPU training on their own RTX 4070, no cloud GPUs, no cloud cost, **no parallel GPU processes**. Claude cannot start jobs on that machine from the cloud session
(`list_computer_folders` was empty); this is the procedure for the owner or for Codex on that PC. Nothing in it has been executed on a GPU yet; the CUDA code path is untested until the first run.

0. Before starting: stop every other GPU job and any Codex benchmark/self-play on that PC (timings and the "one GPU process" rule). Note `nvidia-smi` idle state in the report.
1. Environment (Windows or Linux; Python 3.10+): `pip install numpy chess` and the CUDA build of PyTorch from the owner's chosen index (see pytorch.org; the cloud VM used torch 2.15.0, any 2.x should work, record the version).
   Checkout `claude/nnue-v05`, build `blackthink` (CMake, Release, AVX2 ok) for the export cross-check; `python tools/nnue_pack.py verify --pack <pack>`.
2. **Reproduction run first (N1 pack, 100 k positions):** same command as the CPU run in `docs/V0.5/N1-RESULTS.md`, plus `--device cuda --owner-approved-gpu`, into a new run directory.
   Expectation (not a guarantee): validation loss within about 2 % of the CPU run; a larger deviation is a finding to document, not to hide. Export and run the engine cross-check on the GPU-trained net exactly like the CPU one.
3. Only then the larger run (e.g. 1 M positions): `python tools/nnue_train.py --pack <pack> --out runs/<name> --hidden 128 --epochs 40 --batch 16384 --lr <chosen> --device cuda --owner-approved-gpu`.
   Interrupting is safe: rerun the identical command to resume (resume is bit-identical on a given device type; CPU and CUDA checkpoints are not interchangeable: the run directory records the device type and rejects a change).
4. Report: `nvidia-smi` before/after, wall time, positions/s, final validation loss, `nnue_export.py` report JSON, the BTNN SHA-256. Commit the report (not the run directory) to a `codex/` or `claude/` branch.
5. Strength is only claimed from `tools/sprt.py` against the accepted seeq build (`docs/V0.5/SPRT-PLAN.md`); do not play games on the PC while the GPU job runs.
