# V0.5 progress log (read this first after a context reset)

Branch `claude/nnue-v05` (worktree `/home/user/bt-nnue`, may be gone after a container loss: re-clone). **Base since 2026-12-07 (after `codex/review-v04` @ `f818693197e2`): the V0.4 fallback `seeq`**
= branch `claude/blackthink-v0.4-seeq-rc` @ `916d339` (search = `8b3ed66`, bench 5 = 55472, `docs/V0.4/SEEQ-RC.md`); `claude/nnue-v05` contains it as an ancestor (merge `5f81736`), so the NNUE work differs from the V0.4 source only by the NNUE
additions and the Evaluator hooks in `src/search.cpp`. Codex's independent result: f1 vs seeq -1.7 Elo [-19.6, +16.1] (800 games, inconclusive) -> f1 not confirmed -> seeq. Codex's document records builds/tests of `8b3ed66` but **no explicit "accepted" statement for seeq vs V0.3** and no
strength run of seeq against V0.3; if Codex or the owner require one, it comes before any merge. Earlier commits on this branch (`e095236` ... `e93b995`) were made on the f1 base; the tests were rerun on the seeq base (log below). Rules: no change to `main`; final integration only on the independently released V0.4 source.
No GPU training without the owner's go-ahead; no paid cloud; no third-party weights; no Elo claims without `tools/sprt.py` evidence. Binding documents: `CONTRACT.md`, `LICENSES.md`,
`PIPELINE-REVIEW.md`, `NNUE-CONCEPT.md`, `../NNUE_INTERFACE.md`, `../handover/V0.5-START.md`.

## Status table
| WP | Content | Status | Commit | Evidence |
|---|---|---|---|---|
| P1 | Phase 1: review of Codex pipeline, licences, contract | **done** | `e095236` | `PIPELINE-REVIEW.md`, `LICENSES.md`, `CONTRACT.md`, `arch_v1.json` |
| 1 | `Evaluator` refactor, classical unchanged | **done** (provisional base `45567be`) | `7180a66` | bench 5 = 54080 identical, ctest 5/5 old tests, ASan/UBSan |
| 2 | accumulator stack + feature indexing (scalar), incremental == refresh | **done** | `7180a66` | 927,972 perft-tree nodes x 4 configs + 46,704 random-playout plies: 0 mismatches |
| 3 | BTNN loader + validation + fuzz | **done** | `7180a66` | all truncations, every header bit, 3000 payload bits, 200 random files, 19 semantic rejections |
| 4 | AVX2 inference == scalar, speed | **done** | `7180a66` | identical on 3200 random accumulator pairs incl. max-magnitude nets; speed in `test-logs/v0.5/wp1-4/speed.txt` |
| 5 | data pack + parallel datagen, reproducible shards | **done** | `9f28662` | `nnue_pack.py`, `nnue_datagen.py`; leakage/corruption tests; resumable datagen test; throughput measured (smoke scale) |
| 6 | PyTorch trainer, checkpoints/resume, exporter, float-vs-quantised report | **done** (CPU-verified; CUDA path untested) | `9f28662` | 10 tests; resume bit-identical; Python reference == engine; GPU refusal without approval |
| 7 | net #1 (needs owner's go-ahead for GPU; CPU smoke only before) | blocked: owner go-ahead + accepted V0.4 | | |
| 8 | SPRT preparation vs accepted V0.4 | **prepared** (nothing run) | `ecba092` | `SPRT-PLAN.md`, `sprt_manifest.template.json` (dry run ok), harness smoke with a random net |

## Log (newest last)
### 2026-12-07 — Phase 1
- Codex pipeline reviewed and executed: features 5/5, data 5/5 (real engine = rc binary, bench 5 = 54080), rescore 4/4. Verdict and gaps: `PIPELINE-REVIEW.md`. Eight Codex files vendored byte-identically (`618fed76db48`).
- Licences recorded (`LICENSES.md`): Bullet MIT @ `d8a6bee2654fa47c2ac826a5562d72287d703016` (needs GPU, no CPU backend), PyTorch 2.15.0 (permissive set), NumPy 2.5.3 BSD-3, python-chess 2.0.0 GPL-3 (tool only), Stockfish 16 GPL-3 (openings only, not a teacher).
- Contract fixed: BT-A1 768→H×2→1, H=128 first, SCReLU, 8 piece-count buckets, QA 255 / QB 64 / SCALE 400, BTNN v1 (128-byte header, SHA-256), overflow bounds enforced by the loader, BTDATA v1 32-byte records.
- Trainer decision: own PyTorch trainer primary (verifiable on CPU in the cloud), Bullet optional on the owner's GPU later.
- Open: V0.4 acceptance by Codex (blocks final integration, not the preparation); owner's GPU go-ahead (blocks net #1).

### 2026-12-07 — Phase 2, work packages 1-4 (code on the provisional V0.4 rc base)
- New: `src/sha256.*`, `src/nnue.*` (Network, BTNN loader with the contract's bounds, scalar + AVX2 kernels, runtime dispatch), `src/evaluator.*` (Evaluator abstraction: no-op/classical without a net), search hooks (`ev_.push/push_null/pop/reset`, 4 call sites + 4 evaluate calls), UCI option `EvalFile`, `bench <depth> [net] [scalar]`.
- Tests: `tests/test_nnue.cpp` (ctest `nnue`), helpers `tests/nnue_testutil.hpp`, `tests/gen_testnet.cpp` (random UNTRAINED nets), `tests/bench_nnue.cpp`.
- **Gate 1 (classical unchanged):** `bench 5` = 54080 nodes (identical to rc), ctest perft/search/uci/see/sprt pass. Search code differs from the rc only by the Evaluator hooks.
- **Gate 2 (incremental == refresh):** perft trees of 8 positions (incl. castling, en passant, capture promotions, null moves), H = 16 and 128, SIMD on and off: 927,972 nodes each, 0 mismatches; 300 random playouts (46,704 plies): 0 mismatches.
- **Gate 3 (scalar == AVX2):** 0 differences on every tree node, on 3200 random accumulator pairs (H up to 512, maximum-magnitude nets, saturated worst case = 20000 cp), and on update/refresh kernels incl. int16 wrap-around.
- **Gate 4 (corrupt files):** every truncation, trailing byte, all 1024 header bit flips, 3000 payload bit flips, 200 random byte strings and 19 targeted semantic violations are rejected without crash (also under ASan/UBSan).
- **Mutation check of the gates** (done by hand, not committed): breaking the en-passant square, the queen-side castling rook square, the AVX2 clamp constant, or the null-move copy makes the tests fail (12,731 / 42,055 / 891,723 / 4,184 mismatches), so the gates detect real defects.
- Sanitizers: `tools/run_tests.sh docs/test-logs/v0.5/wp1-4` -> ctest Release 6/6, ASan+UBSan 6/6, TSan `test_uci` pass. Logs: `docs/test-logs/v0.5/wp1-4/`.
- **Speed (gate 6, this VM, random untrained nets):** evaluate H=128: scalar 120.9 ns, AVX2 15.3 ns (x7.9); incremental update (2 sub + 1 add, both perspectives): scalar 384 ns, AVX2 25 ns (x15.4); H=512 evaluate x8.7-9.1. `bench 5` NPS with a random H=128 net vs classical is within run-to-run noise on this shared VM (246.8k / 255.3k (scalar) vs 251.5k classical); that comparison is **not conclusive**, the node counts differ (different eval = different tree) and must be repeated on a quiet machine with a trained net before any NPS statement.
- Open: this code sits on the *unaccepted* rc; before any SPRT or merge it must be rebased onto the independently accepted V0.4 source and all gates rerun.

### 2026-12-07 — Phase 3, work packages 5-6 (data pack, trainer, exporter)
- New tools (no duplicate of Codex code): `tools/nnue_pack.py` (verified Codex dataset -> BTDATA1, optional teacher labels, leakage check), `tools/nnue_datagen.py` (parallel driver around `nnue_data.simulate`, byte-compatible and resumable), `tools/nnue_train.py` (PyTorch trainer, deterministic, checkpoints/resume, validation on the frozen split, GPU refused without `--owner-approved-gpu`), `tools/nnue_export.py` (quantise -> BTNN, float-vs-quantised report, independent Python integer reference + loader, engine cross-check). Runbook: `docs/V0.5/TRAINING.md`.
- Environment: venv `/home/user/venv-nnue` (torch 2.15.0 from PyPI incl. its NVIDIA wheel dependencies; `download.pytorch.org` is not reachable and was not circumvented). Licences updated.
- `tests/test_nnue_train.py` 10/10 (log `docs/test-logs/v0.5/wp5-6/test_nnue_train.txt`), ctest 7/7 with `-DBT_PYTHON=/home/user/venv-nnue/bin/python`. Highlights: BTDATA decode == Codex feature oracle on 300 random positions; Python reference == C++ engine on random nets H=16/128/64(max)/512(max), 62 positions each; real pipeline (datagen 24 games -> export -> pack -> train -> export -> engine cross-check) passes; kill/resume bit-identical; the same run twice identical.
- Mutation checks (by hand): resume without optimizer state, floor instead of truncation in the reference, unmirrored black perspective in the decoder: each makes its test fail.
- **Finding (engine, not fixed):** tiny node limits can abort depth 1 -> no `info` line -> datagen cannot pass that game index (details and proposed post-acceptance fix in `PIPELINE-REVIEW.md` item 10). Datagen uses >= 2000 nodes.
- Measured: datagen ~1.0 M kept positions/hour with 4 workers at 2000 nodes (`--sample-every 1`, 60-game smoke run only); CPU training 71.7 k positions/s (H=128, batch 16384). No real net trained; no strength claim.

### 2026-12-07 — Phase 4, SPRT preparation (WP8)
- `docs/V0.5/SPRT-PLAN.md` + `docs/V0.5/sprt_manifest.template.json` (N1/N2/N3 vs the accepted V0.4 build, `--min-pairs 30`, H0 0 / H1 +10, fresh-opening replication, long TC). `run_campaign.py --dry-run` parses it. Functional smoke: 6 pairs random-net vs classical at 1+0.01: 0/0/12, no forfeit/crash (shows the net is used; not a strength test).
- Status of the user's Phase 4 list: classical unchanged (bench 54080, 5 old ctests); incremental == refresh and AVX2 == scalar (gates 2/3); corrupt files / overflows (loader bounds, max-magnitude tests) / memory errors (ASan+UBSan+TSan logs) done; inference speed measured; SPRT prepared.

### 2026-12-07 — Codex acceptance result and rebase onto `seeq`
- `codex/review-v04` @ `f818693197e2e0caf13ba967168a775c91eed173` (read, not modified): independent builds (Clang 23.1.7, AVX2), f1 CTest 5/5, seeq CTest 4/4; **f1 vs seeq on 400 new openings (seed 20261208), 3+0.03: 218/360/222, -1.7 Elo [-19.6, +16.1], LLR -0.81, inconclusive**, no forfeits. No 10+0.1 run, no CCRL calibration (no verified ratings / opponent binaries). Their V0.5 notes (`docs/V0.5/CODEX-PREPARATION.md`): RTX 4070 12,282 MiB, no PyTorch/nvcc on their PC, parallel-worker datagen patch exists as `work/nnue-parallel-workers.patch` (8 workers fastest at 2k/10k/50k nodes, ~169 raw samples/s at 2k nodes), proposal for a teacher-rescore sidecar keyed by `position_id`. **Not integrated:** my `nnue_datagen.py` already provides a parallel driver; the two should be compared before either is kept (open task); the sidecar proposal differs from the existing `nnue_rescore.py` row format and needs Codex's and my alignment (open task).
- Consequence: pre-registered fallback = seeq. Created `claude/blackthink-v0.4-seeq-rc` @ `916d339` (rc with the search of `8b3ed66`; ctest 5/5, ASan/UBSan 5/5, TSan pass, bench 5 = 55472; logs `docs/test-logs/v0.4/rc-seeq/`). Merged into `claude/nnue-v05` (`5f81736`) after re-applying the NNUE hooks on the seeq search (`a50dc4b`).
- **Gates rerun on the seeq base** (`docs/test-logs/v0.5/seeq-base/`): classical `bench 5` = 55472 = seeq; ctest Release 7/7 (incl. `nnue` and `nnue_train` with `-DBT_PYTHON=venv`), ASan+UBSan 7/7 (the `nnue_train` entry is a no-op skip in that build because it uses the system python without torch; the python suite itself was run separately: 10/10, `test_nnue_train.txt`), TSan `test_uci` pass. `src/` differs from the V0.4 source only by NNUE additions and 16 changed lines in `src/search.cpp`.
- Open decisions for the owner: (1) is `seeq` (`916d339`) the V0.4 source to integrate on, or does the owner/Codex want a seeq-vs-V0.3 acceptance run first; (2) data volume and the first GPU run for net #1.
