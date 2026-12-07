# V0.5 preparation notes

## Hardware and training status

Host inspected on 2026-12-07: Ryzen 7 5700X, 32 GB RAM, NVIDIA RTX 4070, driver 621.40, 12,282 MiB VRAM. C: had 44 GiB free. At inspection the GPU was 0% utilized with 1,418 MiB occupied. The QA venv does not have PyTorch or ONNX Runtime, and `nvcc` is not present on PATH. No GPU training ran. A training throughput estimate cannot be produced until a licensed trainer, CUDA dependencies, a concrete BTNN architecture and a representative dataset exist. The figures in `NNUE-CONCEPT.md` remain planning assumptions.

## Existing data path

The CPU self-play generator is under `tools/nnue_data.py`, with parallel workers and restart-safe game indices in the independent local pipeline patch `work/nnue-parallel-workers.patch`. Its previous Ryzen benchmark found 8 workers fastest at 2k, 10k and 50k nodes. At 2k nodes the 8-worker result was about 169 raw samples/s, about 339 MiB peak process-group commit, with no GPU work. Use the existing pipeline and exact engine SHA/source metadata for data creation. The reviewed worker branch/patch must be integrated into V0.5 before relying on it there.

## Teacher rescoring format proposal

The existing JSONL row contract includes `fen`, `bestmove`, `score_cp`, `mate`, `game_index`, `position_id`, `phase` and `result_stm`. Teacher rescoring should write a separate immutable sidecar keyed by `position_id`, preserving the self-play record. Proposed fields are `position_id`, `teacher_id`, `teacher_version`, `teacher_binary_sha256`, `teacher_options`, `limit_kind`, `limit_value`, `score_cp_stm`, `mate_stm`, `bestmove_uci`, `completed`, and `error`. Store score in side-to-move perspective, matching the existing self-play score convention. Include teacher provenance and hashes in the manifest, and deduplicate by `position_id + teacher_binary_sha256 + limit`. Do not merge labels until a schema test confirms the sign and perspective against known positions.

The V0.5 concept specifies the `BTNN` engine/trainer contract but does not yet define this sidecar schema or a rescore tool. Align the proposal with Claude's architecture and exporter before implementation. Third-party teacher binaries, outputs, and weights require license review. No training was authorized or started in this task.
