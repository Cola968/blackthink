# V0.5 progress log (read this first after a context reset)

Branch `claude/nnue-v05` (worktree `/home/user/bt-nnue`, may be gone after a container loss: re-clone). Base: `claude/blackthink-v0.4-rc` @ `45567be`
= V0.4 release candidate, **not yet independently accepted** (no `codex/review-v04` branch seen on 2026-12-07). Rules: no change to `main`; **final integration only on the
independently accepted V0.4 source** (rebase `claude/nnue-v05` onto the accepted commit, rerun all gates, then SPRT); if acceptance chooses the fallback `seeq` (`8b3ed66`), rebase onto that.
No GPU training without the owner's go-ahead; no paid cloud; no third-party weights; no Elo claims without `tools/sprt.py` evidence. Binding documents: `CONTRACT.md`, `LICENSES.md`,
`PIPELINE-REVIEW.md`, `NNUE-CONCEPT.md`, `../NNUE_INTERFACE.md`, `../handover/V0.5-START.md`.

## Status table
| WP | Content | Status | Commit | Evidence |
|---|---|---|---|---|
| P1 | Phase 1: review of Codex pipeline, licences, contract | **done** | see log | `PIPELINE-REVIEW.md`, `LICENSES.md`, `CONTRACT.md`, `arch_v1.json` |
| 1 | `Evaluator` refactor, classical unchanged | open | | |
| 2 | accumulator stack + feature indexing (scalar), incremental == refresh | open | | |
| 3 | BTNN loader + validation + fuzz | open | | |
| 4 | AVX2 inference == scalar, speed | open | | |
| 5 | data pack + parallel datagen, reproducible shards | open | | |
| 6 | PyTorch trainer, checkpoints/resume, exporter, float-vs-quantised report | open | | |
| 7 | net #1 (needs owner's go-ahead for GPU; CPU smoke only before) | blocked: owner go-ahead + accepted V0.4 | | |
| 8 | SPRT preparation vs accepted V0.4 | open | | |

## Log (newest last)
### 2026-12-07 — Phase 1
- Codex pipeline reviewed and executed: features 5/5, data 5/5 (real engine = rc binary, bench 5 = 54080), rescore 4/4. Verdict and gaps: `PIPELINE-REVIEW.md`. Eight Codex files vendored byte-identically (`618fed76db48`).
- Licences recorded (`LICENSES.md`): Bullet MIT @ `d8a6bee2654fa47c2ac826a5562d72287d703016` (needs GPU, no CPU backend), PyTorch 2.15.0 (permissive set), NumPy 2.5.3 BSD-3, python-chess 2.0.0 GPL-3 (tool only), Stockfish 16 GPL-3 (openings only, not a teacher).
- Contract fixed: BT-A1 768→H×2→1, H=128 first, SCReLU, 8 piece-count buckets, QA 255 / QB 64 / SCALE 400, BTNN v1 (128-byte header, SHA-256), overflow bounds enforced by the loader, BTDATA v1 32-byte records.
- Trainer decision: own PyTorch trainer primary (verifiable on CPU in the cloud), Bullet optional on the owner's GPU later.
- Open: V0.4 acceptance by Codex (blocks final integration, not the preparation); owner's GPU go-ahead (blocks net #1).
