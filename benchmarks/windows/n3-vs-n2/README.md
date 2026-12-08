# N3 versus N2 — reproducible campaign records

Status as of 2026-12-09. All results are local measurements, not official CCRL ratings. Engine SHA-256 `a3655012e875f553e51e3ed30c1f12cc19e801da92e12354202d59991a439d53`; N2 net `9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22`; N3 net `ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e`. N3 came from the completed N2/N3 mixed pack (D1–D6 PASS), H128 QAT, N2 warm-start, WDL 0%, seed 2. Best checkpoint was step 9,316; final training ended at step 10,960.

## Accepted relative evidence

Each pair is one opening played twice with colours reversed. Match concurrency was one pair at a time; the same engine binary was used on both sides, only `EvalFile` differed, `Hash=128`, and the engine is single-threaded by default because it exposes no `Threads` UCI option. python-chess `play()` did not enable pondering. Results below use pair-level pentanomial confidence intervals; no clocked or node-limited Elo is an absolute rating.

| Condition | Pairs / games | N3 W/D/L | Relative Elo (95% CI) | SPRT result | Evidence status |
|---|---:|---:|---:|---|---|
| 2,000 nodes, primary | 100 / 200 | 125/39/36 | +166.2 [+122.8, +215.1] | PASS at pair 52, LLR +3.07 (H1=+20) | Confirmed |
| 5,000 nodes, primary | 100 / 200 | 120/55/25 | +179.5 [+136.8, +227.7] | PASS at pair 37, LLR +2.99 (H1=+20) | Confirmed |
| 5,000 nodes, independent second suite | 100 / 200 | 126/51/23 | +197.9 [+155.8, +246.0] | PASS at pair 43, LLR +3.02 (H1=+10) | Confirmed |
| 5,000 nodes, pooled two disjoint suites | 200 / 400 | 246/106/48 | **+188.5 [+158.1, +221.9]** | No pooled LLR (different H1 alternatives) | Confirmed relative estimate |
| 3+0.03 seconds, prior run | 50 / 100 | 60/35/5 | +214.8 [+161.9, +278.6] | PASS at pair 21, LLR +3.11 (H1=+20) | Confirmed; state finished before later Lichess search |

The 5,000-node two-run estimate pools pair outcomes because opening ranges do not overlap. It does not pool the runs' SPRT LLRs because their H1 alternatives differ. The original 2,000-node opening range was 20–119. A later 100-pair sensitivity run used 0–99, overlapping 80 of the 100 primary openings; it is retained, but is not independent or pooled (131/35/34, +184.0, CI [+139.3, +235.0]).

## Confounded or exploratory records

- 10+0.1 seconds: 50 pairs / 100 games, W/D/L 60/34/6, +209.9 Elo [ +162.7, +265.3 ], SPRT PASS at pair 20. The final JSONL modification was at 00:08:23; a Lichess engine search was logged at 00:08:18, and the campaign report states both ran concurrently. Exclude from release confirmation until repeated under isolated hardware.
- Extra 3+0.03 seconds run: stopped after 63 pairs / 126 games when the same-hardware Lichess report was discovered. State: 77/38/11, +202.1 Elo [+153.5, +259.1], PASS at pair 32, no forfeits. Treat as contaminated exploratory evidence, not a clean clocked result. The restart-safe state and reconstructed PGN are retained in this directory.
- No absolute CCRL-calibrated N3 Elo is reported. The local SpaceDog and Zugblitz binaries have SHA-256 values that differ from `reference_pool.json`; SpaceDog also fails to start on this Windows host, four reference binaries are absent, and the local version identifiers are stale.

## Reproduce / verify

- The primary campaign's raw PGNs, JSONL states, summaries, opening subsets, match manifest, and morning report are preserved under [`source-campaign-2026-12-08`](source-campaign-2026-12-08/).
- The independent Codex fixed-node states, PGNs, logs, manifests, smoke run, and interrupted timed run are in this directory. The old 2,000-node run shares 80 openings with the primary test; do not combine it.
- Exact N3 training/Q3 and data provenance are in [`N3-SESSION-REPORT.md`](../../../../docs/V0.5/N3-SESSION-REPORT.md). N4 readiness and the campaign controller are in [`N4-CAMPAIGN-PREP.md`](../../../../docs/V0.5/N4-CAMPAIGN-PREP.md) and [`campaign_loop.py`](../../../../tools/campaign_loop.py).
- SHA-256 values for the preserved files are in [`SHA256SUMS.txt`](SHA256SUMS.txt).

Hardware: Ryzen 7 5700X, Windows, AVX2 engine, one engine search at a time. Neither side used tablebases. Reference calibration, clean 10+0.1 repeat, and internal AVX2 hotspot profiling remain open.
