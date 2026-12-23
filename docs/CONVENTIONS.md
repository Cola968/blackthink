# Repository documentation conventions

Keep `README.md` short and factual. Put an overview in `docs/INDEX.md`; put detailed experiment results in versioned files; keep raw test evidence under `docs/test-logs/`, handovers under `docs/handover/`, and scripts under `tools/` or `automation/`.

Use descriptive names. Date historical experiments `YYYY-MM-DD` when needed. Avoid competing 'latest', 'final2' and duplicate authoritative reports. Versioned format contracts and reproducibility logs must stay immutable after other work depends on them.

For performance or Elo findings, record source commit, executable and network hashes, hardware, flags, settings, openings, time control, game count, uncertainty and failure modes. Separate `planned`, `measured`, `rejected` and `released`. Local calibrated Elo is never the official CCRL Elo.

**Never relocate operational JSON manifests, active coordination files, checkpoints or training recipes merely for appearance.** Before moving a file, search all references in code, tests, CMake, workflows, scripts and docs; update references and run checks in the same PR. Keep old negative results discoverable.

When adding a noteworthy document, update the subject index and the full catalog. Treat indexes as links, not competing sources of truth. Use a separate branch and PR, not a history rewrite.
