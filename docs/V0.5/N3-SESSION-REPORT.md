# Blackthink N3 campaign — independent QA status

Date: 2026-12-08 (Europe/Berlin)
Branch for this report: `codex/benchmarks` (not `main`)
Status: N3 generation, export, pack, mixture, D1–D6 gate, training, Q3 export, UCI smoke check, and paired fixed-node comparisons completed. Absolute calibration and timed N3/N2 confirmation remain open.

## Provenance and generation

- Generator source snapshot: `claude/n3-integration` commit `5e816efff5289b04fed8232fbd89d3be6aa19716`.
- Engine SHA-256: `a3655012e875f553e51e3ed30c1f12cc19e801da92e12354202d59991a439d53`.
- Native generator SHA-256: `f424d033f3923f50f56b2a23ca1eef88d52d41042e491f86184bdb77b644bf3d`.
- Python generator/exporter SHA-256: `c96de4220860753c49bd838ab53a182a32504aa629521d6bcb51d08abf2a38f1`.
- Teacher: independently confirmed N2 H128 QAT from `claude/nnue-v05-strength` commit `9bfa112e6303e4113516258bf1b27825570a6358`, net SHA-256 `9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22`.
- N2 warm-start checkpoint SHA-256: `7d01900a1006fa772528d4e3db160a233dc79b1f8791ea72d822fd27f4881caf`.
- Seed `4242003`; eight workers; 2,000 nodes/game; 8 random opening plies; sample every 3 plies; max 300 plies.
- 168,000 game records completed: 5,000-game pilot plus 163,000 production games. Production generation took 11,269.4 s; observed rate 867.8 games/min. This is game throughput, not position throughput.
- 39 Python-generator fallbacks were recorded at unique game indices. Independent review found each is a terminal checkmate record after 4–7 plies with zero samples; the complete pack preflight verified every game/config/hash/replay before packing. No fallback records were synthesized.
- PCR deviation: the N3 plan's PCR prerequisite was unavailable (`PCR-RESULTS.md` was absent from the verified expected path, fetch returned 404). The owner authorized the pilot and production run at 2,000 nodes. This is disclosed as a protocol deviation, not a passed PCR gate.

## Export and pack results

- Export: 168,000 game records; 4,006,728 unique filtered positions: 3,602,014 train and 404,714 validation.
- Export wall time was 10,620 s (19:51:20–22:48:20); measured throughput was 377.3 filtered positions/s. The start timestamp is the exporter temp-directory creation time, end timestamp is final atomic export completion.
- Export filters: check 669,313; duplicate 54,375; large score 511,126; mate 133,389; opening overlap 4; tactical best move 1,239,009; unfinished 45,472.
- Export manifest SHA-256: `5fb27701a86de5107285b5acbadc4ea99b520a3f3ca4a7d1938e36fa313dfded`.
- Full export audit ran as the mandatory `verify_dataset` precondition of packing. It checked the 168,000 ordered game files, hashes, config binding, legal replay, row identities, seeded split, evaluation-opening exclusion, filter constraints, unique positions, shard hashes, and row counts.
- N3 BTDATA pack removed 45 network-identical duplicates; final rows: 3,601,969 train, 404,714 validation. Pack manifest SHA-256: `b831d1972325499c8a39c97052182ed402abacbf861da62c97f4a3470a9f3978`.
- Combined N2/N3 pack was built and internally verified: 4,500,000 training rows (900,000 N2 / 3,600,000 N3) and 507,576 validation rows (102,869 N2 / 404,707 N3). It dropped 723 old-train, 70 new-train, and 7 new-validation cross-source network duplicates; no evaluation-opening positions were present.
- Final mixed-pack D1–D6 report: all six gates PASS. Train/validation duplicates and position overlap are zero; evaluation-opening overlaps are zero; there are no unknown results; label Spearman is 1.000 in both splits; all eight training buckets exceed 500 rows; black-to-move fraction is 49.61% train / 49.68% validation. QC JSON is `work/blackthink-n3-production-2026-12-08/n3-dataqc.json`; Markdown is `.../n3-dataqc.md`.
- Opening exclusion input SHA-256: `bbade04a34696b057baccd9e1b2929ce07dd8ff72814a914888db4383059671a`; it is the concatenation of `balanced_8ply.txt`, `balanced_8ply_confirm.txt`, and `n2-evaluation-400.txt`, with original suites unchanged.

## Training and strength decisions

N3 training was authorized locally and completed using one CUDA process on the RTX 4070: H128 QAT, 40 epochs, batch 16,384, AdamW lr 0.0001 with final ratio 0.01 and weight decay 0.1, exact N2 warm-start checkpoint, WDL lambda 0%, seed 2, checkpoint every 100 steps, `save-best`. Wall time was 17 min 55 s; the final checkpoint is step 10,960, and best validation loss 0.001566 occurred at epoch 34 / step 9,316. `best.pt` SHA-256: `096125881048cfaee087fb3ae7f3b3aa01fc5b5448557396575e0b2037ec75d5`; final resumable `checkpoint.pt` SHA-256: `ec1db97b40c11d4249f193c9da4ab58321bc30eea26cedb218eb5b32aaeb7db2`.

Q3 export completed from the best checkpoint. `n3-best-verified.bnn` SHA-256: `ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e`; `q3-report.json` SHA-256: `f368975a3e012c70a96bd4b0f2f3ec5a8c3928140d55e48f51e810f1fa232459`. Quantization-grid fidelity passed on 100,000 positions (maximum absolute error 1.000142 cp, mean 0.499203 cp); the engine cross-check passed 6/6 positions with zero mismatches. Integer validation score MSE was 0.00156645. The float-vs-quantized diagnostic had max 40.76 cp and mean 8.39 cp; the exporter’s stated PTQ mean/max gate is explicitly nonbinding for this QAT run. A first UCI export check failed with Windows status `0xC0000135` because the child could not find LLVM MinGW runtime DLLs; adding the existing MinGW `bin` directory to the test process’s temporary `PATH` fixed launch without changing system settings. UCI handshake, network load, `go nodes 2000`, bestmove, and clean exit then passed.

The original 2,000-node campaign completed 100 opening pairs/200 games: W/D/L 125/39/36, +166.2 Elo, 95% CI [+122.8, +215.1], SPRT PASS at pair 52 (H1=+20, LLR +3.07), no forfeits. A second 2,000-node run completed 100 pairs with 131/35/34 and +184.0 [+139.3, +235.0], but used openings 0–99 while the original used 20–119; 80 pairs overlap, so it is a sensitivity rerun, not independent evidence and must not be pooled.

At 5,000 nodes the original 100 pairs/200 games yielded 120/55/25, +179.5 Elo, 95% CI [+136.8, +227.7], SPRT PASS at pair 37 (H1=+20, LLR +2.99). A second 100-pair run used a disjoint opening range and yielded 126/51/23, +197.9 [+155.8, +246.0], SPRT PASS at pair 43 (H1=+10, LLR +3.02). The pooled independent 5,000-node pentanomial is W/D/L 246/106/48, +188.5 Elo, 95% CI [+158.1, +221.9]. The two SPRT LLRs are reported separately because the runs used different H1 alternatives; they are not pooled. All games had zero forfeits. The CI is the paired-pentanomial normal approximation, not a CCRL rating.

The prior 3+0.03 run completed 50 independent opening pairs/100 games before midnight: W/D/L 60/35/5, +214.8 Elo, 95% CI [+161.9, +278.6], SPRT PASS at pair 21 (H1=+20, LLR +3.11), no forfeits. Its state file timestamp (23:53 on 2026-12-08) precedes the later Lichess search event at 00:08 on 2026-12-09. The prior 10+0.1 run scored 60/34/6, +209.9 [+162.7, +265.3], but its final state timestamp (00:08:23) coincides with a reported active Lichess search (00:08:18) and the campaign report says the test ran alongside that game. Treat it as hardware-confounded and do not use it as release confirmation.

An extra 3+0.03 run was stopped after 63 pairs/126 games once the conflicting live-game report was found. It had 77/38/11, +202.1 [+153.5, +259.1], SPRT PASS at pair 32, no forfeits, and is retained as exploratory only because it may overlap shared hardware with the Lichess process. It is not pooled with the prior time-control result. The restart-safe state and reconstructed PGN are retained under `benchmarks/windows/n3-vs-n2/`.

Thus fixed-node and the pre-existing uncontaminated 3+0.03 comparison support a strong relative N3 gain over N2; the 10+0.1 condition still requires a repeat while the Lichess engine is known not to be using the same CPU. Do not start a high-load N4 generation or CPU profiler while that shared-use status is unresolved. The local calibration pool declares six verified 2026-12-05 CCRL Blitz ratings, but only two binaries are present; both local SHA-256 values differ from the pool records, SpaceDog fails to start with a Windows system-DLL relocation error, and version IDs are stale. The other four binaries are absent. No absolute CCRL-calibrated Elo is reportable.

Absolute CCRL-scale calibration is blocked by local binary availability: the verified pool describes six ratings, but only SpaceDog 0.97.7 and Zugblitz 1.3.2 binaries are present under `work`. No absolute rating is reported. The report's references are the December 5, 2026 CCRL Blitz ratings, not official CCRL placements.

## Next-generation and performance work

N4 remains gated on a confirmed N3 strength gain. Its 25M-position scale-up uses new seeds and new campaign artifacts; no position reuse or external labels/weights. A restart-safe state-machine design with exclusive campaign/GPU locks, append-only stage hashes, resume/verify-only and no destructive reset is documented in `NEXT-NNUE-GENERATION-PREP.md`.

The AVX2, move generation, accumulator, TT, and ordering findings in that document are source-review hypotheses, not benchmark results. Profiling is deferred until the current data/QC/training work is idle. Dark C. Helmet 2 and Opus 5.5 benchmark reports were reviewed for methods only; no source code, model weights, or labels were copied.
