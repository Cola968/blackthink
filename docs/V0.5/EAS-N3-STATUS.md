# EAS status (2026-12-09) — preparation, no measured values yet

- Source of the task: `experiments/v15/README.md` on `codex/v15-eas-style` (V15 style variants are all OFF; pressure and root-ordering showed no confirmed gain on N2).
- **Cloud N3 pipeline stopped on purpose.** Codex already completed generation (168,000 games), export, pack, mix, D1–D6 and GPU training of N3 (`ae2d213b…`, +188.5 [+158.1,+221.9] vs N2 at 5,000 nodes, see `benchmarks/windows/n3-vs-n2/` on `codex/v15-eas-style`).
  Continuing the cloud generation would duplicate that. The cloud generator had made 103,593 games (kept on disk in `/home/user/nnue-data/n3/data/N3/games`, nothing deleted).
- **Official EAS tool V6.0** (SPCC, `engines_aggressiveness_statistics_tool_v6.0.7z`, SHA-256 prefix 201ccd81d4dee822) downloaded after allowing `www.sp-cc.de`; it is a Windows batch tool with .exe helpers, run here through wine
  (`/home/user/eas-work/run_eas.sh`, results `/home/user/eas-work/out/`). First input: Codex' real N3-vs-N2 PGNs (players `candidate` = N3, `baseline` = N2), fixed-node and timed sets evaluated separately.
  This is **not** the 1,000-game reference-pool baseline the README requires; it is a relative N3-vs-N2 EAS from identical games.
- **Blocker for own variants:** the N3 net file is not in any repository branch I can read. For engine/net experiments on N3 the owner or Codex must commit `n3-best-verified.bnn` (0.2 MB, SHA `ae2d213b2d46…`).
  The V14/V15 engine package (match_v9/v15 scripts) is not in the repo either; my SPRT tooling (`tools/sprt.py`) works with the V0.4-based engine plus `EvalFile`.
- Own-data rule stays: only Blackthink self-play, labels only from verified Blackthink (N2/N3) teacher search; attack-rich share 5/10/20 % only as a separate ablation, ordinary positions kept.
