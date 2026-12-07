# Review of the Codex NNUE pipeline (phase 1) and reuse plan

Reviewed 2026-12-07 by Claude: `codex/nnue-data-pilot` `300ec05e865c` (PR #5) and `codex/nnue-teacher-rescore` `618fed76db48` (PR #6, contains the first).
Read in full: `tools/nnue_data.py`, `tools/nnue_features.py`, `tools/nnue_rescore.py`, their tests and `docs/V0.5/{SELFPLAY-DATA,TEACHER-RESCORE}.md`.
Executed (worktree on `618fed7`, engine = release candidate `45567be`, bench 5 = 54080): `tests/test_nnue_features.py` 5/5, `tests/test_nnue_data.py` 5/5 (incl. real-engine resume),
`tests/test_nnue_rescore.py` 4/4. The branches are Codex's; **Claude does not modify them**. Everything below is either reuse as-is or a new file in `claude/nnue-v05`.

## What exists and is reused unchanged
| Need | Codex component | Verdict |
|---|---|---|
| Deterministic CPU self-play, per-game atomic records, replay validation, resume | `nnue_data.py generate` | **reuse** (sound design: per-game seed from `(seed, index)`, binary/generator hashes in config, full replay check of every stored game) |
| Filters, game-level train/validation split, global de-duplication, shard SHA-256 manifest, verifier | `nnue_data.py export` / `verify` | **reuse**; split is by game, de-duplication ignores move counters, so a position cannot be in both splits (this is the "no train/test overlap" guarantee of phase 3) |
| Teacher labels on the same positions, receipts, locking, resume | `nnue_rescore.py` | **reuse** for self-distillation with a Blackthink teacher; external teachers stay off (`LICENSES.md`) |
| Reference feature encoder + `delta` oracle | `nnue_features.py` | **reuse as independent oracle** for the C++ feature code (index formula identical to `CONTRACT.md` §1 and to bullet `Chess768`; the engine test compares against it) |

## Findings (none blocks reuse; items 1-3 need new code, in new files)
1. **No binary training format.** Shards are JSONL with FEN strings: fine for audit, far too slow to feed a trainer. → new `tools/nnue_pack.py` converts verified shards to `BTDATA` (contract §5), keeping the split and manifest chain.
2. **Generation is strictly sequential** (one game at a time in one process). Fine for the pilot (4 games), too slow for millions of positions. → new `tools/nnue_datagen.py` drives the *same* `simulate`/`validate_game`/`atomic_text` functions with a process pool over missing game indices (same on-disk format, same resume rule), instead of a second generator.
3. **The score label comes from the generating engine at a fixed small node count**, i.e. from the classical evaluation. For net #1 this is the intended bootstrap (own data), but label quality bounds net quality; the planned remedy is Blackthink self-distillation through `nnue_rescore.py`, evaluated by an ablation (original vs teacher labels, same split and budget, as Codex also recommends).
4. `result_stm` is `1.0/0.5/0.0` from the side to move with claimable draws (`claim_draw=True`) — consistent with the contract's wdl (2/1/0); unfinished games are excluded by default (good). `include_unfinished` rows have `result_stm = null` and must be masked in the loss (packer maps to `wdl=255`).
5. Mate scores are stored separately and excluded by the exporter (good); the rescorer keeps `mate` separately too; the packer drops teacher-mate rows and counts them.
6. `phase()` uses piece-count thresholds (≤12 endgame, ≤24 middlegame) without balancing; the exporter reports counts but does not enforce a mix. The trainer logs counts per bucket; balancing is a later tunable.
7. Replay validation in Python (`board.is_game_over(claim_draw=True)` per ply, `board.outcome(claim_draw=True)`) probably costs more than linear time per game because repetition checks scan the move stack; this is a suspicion from reading the code, **not measured**. Throughput of generate + validate must be measured before data volume is planned.
8. The generator accepts only executables whose UCI name starts with "blackthink" and records `source_commit` as an operator-supplied string; the binary hash is what is verifiable. Datagen runs must record both and use a frozen, accepted engine (V0.4 acceptance first).
9. Sharding is `position_id % shards` and the split is by game: shard files are therefore not shuffled across games; the trainer shuffles in memory per epoch (seeded), the packer keeps shard order for reproducibility.
10. **Engine finding that breaks resumable generation (not a Codex bug).** With a tiny node limit the V0.4 search can be stopped before depth 1 completes
    (reproduced: `go nodes 300`, game 5 ply 28 of the default seed, FEN `r2q2kr/pppbn1b1/2n2p2/3pp1pp/PP1PP3/2PB1N2/2QN1P1P/R1B1R1K1 w - - 2 15`): the engine then prints **no `info` line** and plays the fallback
    move (`c1a3`), so `nnue_data.simulate` raises "engine omitted search score" for that game index, deterministically, and the run can never pass that index. Not observed in 60 games at
    2000 nodes (default) but not excluded; the test pipeline uses 2000 nodes. Not changed here (the rc search is frozen for acceptance); **proposed fix after acceptance:** never apply the node/time limit before
    the depth-1 iteration has completed (robustness, no heuristic). Until then datagen must use >= 2000 nodes and a failed index must be reported, not skipped (the exporter requires contiguous indices).
    **Update 2026-12-07 (N1 run):** the first N1 generation (seed 4242001, 2000 nodes, frozen seeq binary) stopped after 6494 of 6500 games with `ValueError: game 131, ply 36: engine omitted search score`
    (1 failing index in the 6,494+ games that were played, i.e. the failure also happens at 2000 nodes, about 1 per 6,500 games). Game 131 can never pass with the seeq binary, so that run cannot be exported (gap).
    Decision (owner accepted seeq; this is a node-limit-only robustness change, no search/eval behaviour with time or depth limits changes): `src/search.cpp` now applies a node limit only after the depth-1
    iteration has completed (`first_iteration_done_`), regression test `test_node_limit_robustness` in `tests/test_nnue.cpp` (the position above at `go nodes 300`, and `go nodes 1`). `bench 5` is unchanged (55472, depth-limited).
    Evidence that the change does not alter the data: games 0-199 (excluding 131) regenerated with the patched binary have byte-identical `moves`, `samples`, `result`, `termination` to the seeq binary
    (199/199; only `config_sha256` differs because it covers the engine hash). The N1 data were then **regenerated completely with the patched binary** (`n1-run2`) so that one directory has one engine hash;
    the first directory (`n1-run`, 6494 games) is kept only as evidence and is not used for training. The change exists only on `claude/nnue-v05`, not on `claude/blackthink-v0.4-seeq-rc`.

11. **Engine finding: unlocked flush of `cout` by the reader thread duplicates/drops UCI output lines (pre-existing in V0.4 seeq; not a Codex bug).** The regeneration run `n1-run2` stopped at game 4343 with
    `illegal uci: 'a7b8'` (a replay of the previous bestmove), and stress replays of random indices (6 parallel workers) reproduced it: 4 failures in about 11,000 replayed games (indices 4343, 5611, 3584, 421; about 1 per
    2,750 games, about 1 per 3e5 searches). Replaying the same index alone never failed (not deterministic). Diagnosis: with the instrumented engine the stderr log showed ONE `bestmove` send for the failing search, while the
    engine's captured stdout (`| tee`) contained the same `bestmove` line TWICE and the GUI-side log showed a missing `info depth 4` line in another trace. Cause: `main.cpp` calls `std::ios::sync_with_stdio(false)`, and
    `std::cin` is tied to `std::cout` by default, so every `getline` on the UCI thread flushes `cout` **without** `out_mtx_` while the search thread writes `info`/`bestmove`; with `sync_with_stdio(false)` the
    stream buffer is not thread-safe, so output can be written twice or lost. A duplicated `bestmove` is read as the answer to the next `go` (illegal/stale move, i.e. a forfeit in a game; a lost line would be an `info`
    line missing). Fix (output behaviour only, no search/eval change): `Uci::loop` does `in.tie(nullptr)`; test `test_input_not_tied_to_output`. Evidence the fix works is statistical (a race): see `PROGRESS.md`.
    The same defect exists on `claude/blackthink-v0.4-seeq-rc` (916d339) and `main`'s lineage; it has **not** been changed there (the accepted base stays untouched) — **recommendation to the owner:** carry the one-line fix
    into the V0.4 line before any release.

## Bullet vs. PyTorch (decision for phase 3)
- **Own PyTorch trainer (`tools/nnue_train.py`) = primary.** Reasons: it can be verified end to end in this CPU-only cloud (checkpoint/resume bit-identity, export, float-vs-quantised error), it exports `BTNN` directly (no converter that could silently diverge), licences are permissive (`LICENSES.md`), and the same code runs unchanged on the RTX 4070 after the owner's go-ahead (`--device cuda`).
- **Bullet = optional accelerator, not a dependency.** MIT, best-in-class throughput, `Chess768` index layout identical to ours (checked in `crates/bullet_lib/src/game/inputs/chess768.rs`: `[0,384][color] + 64*piece + sq`, opponent perspective `sq ^ 56`). Its API is moving (`crates/{compiler,gpu,trainer}`), it has **no CPU backend** (features `cuda`/`rocm`/`metal`), so it cannot be exercised in the cloud; data would go through its text format `<FEN> | <score> | <result>` + `bullet-utils`, and its `quantised.bin` would need a converter to `BTNN` (bias scale there is `QA*QB`, ours `QA*QA*QB`). Provided later as `tools/bullet/` example + converter **only if the owner wants it**, pinned to a commit; unverified until run on the owner's GPU.

## Duplicate-work rules
No second self-play generator, no second feature oracle, no second dataset verifier, no second rescorer. New files only: `tools/nnue_pack.py`, `tools/nnue_datagen.py` (thin driver importing `nnue_data`), `tools/nnue_train.py`, `tools/nnue_export.py`, `src/nnue*.{hpp,cpp}`. If Codex changes the shared format, `tests/test_nnue_pack.py` fails first.

## Vendoring (so that tools and tests run on this branch)
The eight Codex files `tools/nnue_{data,features,rescore}.py`, `tests/test_nnue_{data,features,rescore}.py`, `docs/V0.5/{SELFPLAY-DATA,TEACHER-RESCORE}.md` were copied
**byte-identically** from `codex/nnue-teacher-rescore` @ `618fed76db48` (authorship: Codex). They must not be edited on `claude/nnue-v05`; check with
`git diff origin/codex/nnue-teacher-rescore -- <file>` (must be empty). Changes belong on Codex's branch; a later merge of the Codex branches then has no conflict on these files.
