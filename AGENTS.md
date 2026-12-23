# Blackthink — development instructions

- Keep `main` stable; use separate feature branches and pull requests for independent changes (e.g. `claude/movegen`, `codex/perft`).
- Read the roadmap and existing implementation before introducing changes. Do not rewrite another contributor's branch or force-push.
- Use C++20 as the initial engine language; keep GPU integration optional. Do not add large dependencies before a demonstrated need.
- Prioritize rules correctness: perft, make/unmake invariants, castling, en passant, promotions, check evasion, draw handling and UCI compliance.
- Benchmark repeatably. Record commit, compiler, flags, CPU threads, GPU settings, hash, opening set, time control, game counts, W/D/L and uncertainty. Never claim an Elo gain without controlled evidence.
- Preserve reproducible baseline builds; one testable hypothesis per performance patch. Candidate changes may be rejected.
- Do not start overlapping GPU-heavy jobs, terminate unknown processes, reboot, use paid cloud compute, or upload proprietary data without explicit authorization.
- Document third-party code, datasets, weights and their licenses. Do not copy existing engine code or weights without checking applicable terms. Project license remains undecided.
- Never use Blackthink to assist a player in a live rated human chess game.

## Project memory (read first)
The development state is **not** on `main`. Before doing any work, read the central project memory on branch `claude/project-memory`: `git fetch origin claude/project-memory && git show origin/claude/project-memory:docs/coordination/PROJECT-MEMORY.md`
