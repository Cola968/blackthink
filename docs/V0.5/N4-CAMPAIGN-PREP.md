# N4 campaign start record and gates

Status: prepared, not launched. No N4 output directory or N4 training run has been created. This note and `tools/campaign_loop.py` are on `codex/benchmarks`; no edits were made to `main` or Claude's development branches.

## Evidence required before start

- N3 H128 QAT WDL 0% checkpoint came from the completed N2/N3 mixed pack with D1–D6 PASS. The best `best.pt` is SHA-256 `096125881048cfaee087fb3ae7f3b3aa01fc5b5448557396575e0b2037ec75d5`; exported `n3-best-verified.bnn` is `ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e`.
- N3 versus N2 independently passed paired SPRT at 2,000 nodes in the primary 100-pair run (+166.2 Elo, 95% CI [+122.8, +215.1]) and at 5,000 nodes in two disjoint 100-pair opening samples. The pooled 5,000-node result is W/D/L 246/106/48, +188.5 Elo, 95% CI [+158.1, +221.9]. These are relative, node-limited results; the overlapping 2,000-node sensitivity rerun is not pooled.
- A separate 3+0.03 run passed on 50 disjoint opening pairs (100 games, +214.8 Elo, 95% CI [+161.9, +278.6], SPRT PASS). The 10+0.1 run ended with a live Lichess search on the same hardware and is confounded. An extra 3+0.03 run was halted at 63 pairs after that conflict was found and is exploratory only. Absolute CCRL-scale calibration is blocked by ineligible local binaries. N4 remains gated on a clean 10+0.1 repeat and the separately documented cross-corpus deduplication prerequisite.

## Frozen N4 proposal

- New campaign ID: `blackthink-n4-production-2026-12-09` (use a unique date/ID if start is later).
- Source snapshot: Blackthink N3 generator/engine snapshot commit `5e816efff5289b04fed8232fbd89d3be6aa19716`; build and checksum the exact engine and `bt_selfplay.exe` immediately before launch.
- Self-play teacher: only the verified Blackthink N3 net above. No outside engine labels, weights, or teacher.
- Initial recipe: H128 QAT control, WDL 0%, N3 `best.pt` warm-start; use the confirmed N3 optimizer/schedule as the initial baseline. Architecture experiments H256/H512 remain separate and must use the same frozen data boundary.
- Fresh deterministic seed: `4242004`; eight workers; existing validated native generator; 2,000 sampled search nodes, random 8-ply opening, sample stride 3, max 300 plies. Keep the 39 reviewed N3 Python fallbacks and PCR deviation only in N3's provenance; N4 gets its own fresh audit and PCR status.
- Target: at least 25,000,000 unique accepted positions after export, deduplication, and pack verification. N3 yielded 3,601,969 pack rows from 168,000 games (21.44 rows/game); a planning estimate is about 1.17M games, or 1.28M with a 10% margin. At N3's measured 867.8 games/min this would be roughly 24.6 hours at eight workers; this is a projection from N3, not an N4 speed claim. Actual accepted rows/s and ETA must be recomputed from the N4 pilot.
- Extend an incomplete generation by increasing the target game index on the exact same immutable generator config; `games` is a requested range bound and is not part of the content config. Never change seed, network, engine, or generation parameters mid-run. Each export/pack attempt gets a new immutable output path; no overwrite.
- Exclude all positions from previous Blackthink training/evaluation corpora by network key, as well as all three frozen evaluation suites. Record prefilter/overlap counts; if the cross-corpus duplicate filter is not implemented and verified, stop before training.
- Stop after 5,000 generated games for a throughput/quality pilot. Continue only after native/Python fallback audit, provenance hashes, export verification, and D1–D6 pass. Export only after the generation range is complete. Train one GPU process only after pack/QC pass, with the separate global GPU lock.

## Restart-safe loop

`tools/campaign_loop.py` is implemented with append-only fsynced events, one campaign lock, a hash-bound immutable manifest, per-stage logs, completed-artifact hashes, GPU idleness preflight, and `status`, `resume`, `verify-only`. Its three tests passed on Windows. The controller does not itself synthesize N4 commands or decide quality gates; the N4 manifest must contain explicit argv arrays and required artifact paths for each stage. The current generator/trainer own their data-range/checkpoint resume semantics. A stale lock fails closed and is never deleted automatically.

Planned sequence: preflight/provenance → small generation pilot → full generation resume → fallback and corpus-overlap audit → export → export verify → pack → pack verify → D1–D6 → N3-warm-start QAT WDL0 → Q3 export/UCI verification → fixed-node paired tests → timed paired tests → calibrated-reference gauntlet. Stop immediately on any failed gate. N4 adoption/scaling beyond 25M requires a confirmed N4-over-N3 gain at both fixed nodes and equal-time conditions; do not promote on loss alone.

## Outstanding dependencies

The calibration pool has six official CCRL Blitz ratings dated 2026-12-05, but four binaries are absent. The local SpaceDog and Zugblitz binaries do not match the SHA-256 values recorded in `reference_pool.json`; UCI version names are stale in the pool notes, and SpaceDog fails to start on this Windows environment with an illegal system-DLL relocation error. These two local files are not currently eligible for calibration. Obtain and verify compatible reference binaries through authorized sources before assigning absolute Elo.
