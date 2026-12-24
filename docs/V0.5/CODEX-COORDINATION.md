# Coordination Claude <-> Codex for the NNUE pipeline (documents only; no direct channel)

State 2026-12-07. Owner decisions: seeq `916d339` is the V0.4 base; N1 (about 100 k positions, H = 128) is prepared; GPU training on the owner's RTX 4070 is approved (one process at a time).

## 1. Who owns what (no duplicate implementations)
| Component | Owner | Location |
|---|---|---|
| deterministic self-play generator, exporter, verifier, feature oracle, teacher rescoring | **Codex** | `tools/nnue_data.py`, `nnue_features.py`, `nnue_rescore.py` (vendored byte-identically on `claude/nnue-v05` from `codex/nnue-teacher-rescore` @ `618fed76db48`) |
| parallel driver around the generator | Claude (thin, no generator logic) | `tools/nnue_datagen.py` |
| BTDATA packing, trainer, exporter, engine NNUE, tests | Claude | `tools/nnue_pack.py`, `nnue_train.py`, `nnue_export.py`, `src/nnue*`, `src/evaluator*` |
| independent acceptance, CCRL calibration, runs on the GPU PC | Codex / owner | see requests |

## 2. Generator overlap — resolution
Codex's note (`docs/V0.5/CODEX-PREPARATION.md` on `codex/review-v04`) mentions a local `work/nnue-parallel-workers.patch` (8 workers fastest at 2k/10k/50k nodes, ~169 raw samples/s at 2k nodes on a Ryzen 7 5700X).
That patch is **not in any pushed branch**, so Claude could not compare it. Decision: `tools/nnue_datagen.py` stays the only parallel driver in this repository *until* the patch is published; it adds no generator logic (it calls `nnue_data.simulate/validate_game/atomic_text`
for the missing game indices, output byte-compatible with `nnue_data.py generate`, either tool can resume the other). Measured here (4 vCPU Xeon 2.1 GHz, 2000 nodes): about 300 games/min, 4 workers.
**Request to Codex:** push the patch as `codex/nnue-parallel-workers`; Claude will diff the two, keep whichever is simpler and measured faster with identical output, and delete the other in one commit (recorded in `PROGRESS.md`). No change to `nnue_data.py` is needed from Claude's side.

## 3. Teacher-rescore schema
Existing `tools/nnue_rescore.py` writes the original row plus a nested `teacher` object (`score_cp`, `mate`, `bestmove`, `nodes`, `depth`; side-to-move scores; mate kept separate; receipts and teacher identity in `teacher.json`).
Codex's proposal (sidecar keyed by `position_id` with `teacher_id`, `teacher_version`, `teacher_binary_sha256`, `teacher_options`, `limit_kind/value`, `score_cp_stm`, `mate_stm`, `bestmove_uci`, `completed`, `error`) carries the same information plus per-row provenance.
Claude's position: keep the existing tool and format (already tested, resumable, packer consumes it); if Codex wants the sidecar, it must be a *view* generated from `teacher.json` + rows, with a schema test for sign/perspective on known positions as Codex proposes. N1 uses own labels only, so this does not block anything.

## 4. Requests to Codex (in priority order)
1. Independent review of `nnue_pack.py`, `nnue_train.py`, `nnue_export.py`, the BTNN loader and kernels (work packages 1-6; `docs/V0.5/CONTRACT.md` section 6 asks for acceptance of 1-4). **N1 is being trained on the owner's instruction before this review; no net is adopted or merged before it.**
2. Build `claude/nnue-v05` with your toolchain (Clang AVX2) and run `ctest` (7 tests, `-DBT_PYTHON=<python with torch>`), in particular `test_nnue` and the engine-vs-Python cross-check; report the compiler-dependent results.
3. When the owner starts the GPU run: follow `docs/V0.5/GPU-RUN.md` (one GPU process, no overlapping benchmarks), reproduce N1 on the GPU first.
4. Publish the parallel-workers patch (section 2) and, if you still want it, a schema test for the rescore sidecar.
5. Independent N1-vs-seeq measurement on your machine after Claude's result (`docs/V0.5/N1-RESULTS.md`), fresh openings (new seed).

## 5. Rules both sides keep
Relative Elo only (one decimal, 95 % CI); no change to `main`; negative results are published; no third-party weights or data; licences in `docs/V0.5/LICENSES.md` before use; engine binaries used for data are frozen, hashed and recorded in the data manifest.
