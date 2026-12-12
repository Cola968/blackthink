# Blackthink N5 night handoff

Updated: 2026-12-12 23:22 MEZ  
Branch: `codex/n5-acceptance-w39`, current remote base `8d40235`  
`main` unchanged. No release tag or Lichess deployment.

## Current decision

Candidate A (the frozen N5/WDL15 network) remains the reference until a direct paired time-SPRT supports changing it. C_R2 is the strongest new candidate in the completed 504-position score-quality screen, so it is the only new net in the current direct comparison. The SPRT is still running; at this update 10 pairs (20 games) are durable. No verdict is available.

The first attempted time test used `0.6+0.006`, which this local Python runner interprets as seconds, not minutes. It recorded 13 pairs and one candidate time forfeit. That run was stopped and excluded. The replacement uses `3+0.03` seconds, one game pair in flight, and the same A/C_R2 N5 binary. At 23:22 it had 20 durable pairs / 40 games, W/D/L 11/20/9, Elo +17.4 [-50.7,+86.8], LLR +0.19, zero forfeits. This is OPEN/INCONCLUSIVE, not a verdict. The valid test continues until a bound is crossed or 500 pairs (1,000 games) finish.

## Frozen baseline and Syzygy package

- Pure-search test engine: `_n5-check/build/n5/n5.exe`, SHA-256 `694076e667baa2789d6d9b23a6947d1bd777a626183d79d8e7ca419e105af09e`.
- A / WDL15 net: `_n5-check/build/n5/recovery/N5-WDL15-TB-offline/wdl-15.bnn`, SHA-256 `62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19`.
- Previously tested Syzygy-enabled engine: `_n5-check/build/n5/recovery/N5-WDL15-TB-offline/blackthink.exe`, SHA-256 `6f8896a2e91d2990db3543f39e27ec35cec9d72b52e5d6f0173c961bc75aabd9`.
- External 3â€“5-man table path: `..\syzygy-345`; tables are not inside the binary package. The package's `OFFLINE.txt` records that the adapter is experimental and historical tactical gates remain open.
- UCI configuration: `EvalFile=<selected .bnn>`, `SyzygyPath=..\syzygy-345`, `Syzygy50MoveRule=true`, `Threads=1`, `Hash=16`, `OwnBook=false`; `Ponder` remains off.

## NNUE candidates and 504-position comparison

The evaluated set is `_n5-check/tests/data/n5_recovery_504.csv` (504 unique positions, 84 per category, balanced by side). Search engine and switches are identical; A reuses the already completed `N5-moves.jsonl` result, whose executable hash matches the pinned N5 binary and whose WDL15 net hash matches A. B, C and C_R2 were evaluated at 25,000 nodes and 12 ms. Gross misses are the existing judge's independent 100k/500k verification count, not game losses.

| Net | 25k: within 50 cp / gross misses | 25k depth / median NPS | 12 ms: within 50 cp / gross misses | 12 ms depth / median NPS |
|---|---:|---:|---:|---:|
| A / WDL15 | 438/504 / 19 | 8.32 / 3,408,644 | 445/504 / 16 | 9.14 / 3,380,206 |
| B | 429/504 / 21 | 8.23 / 2,958,772 | 437/504 / 18 | 8.89 / 3,130,972 |
| C | 439/504 / 18 | 8.24 / 2,929,892 | 436/504 / 18 | 8.92 / 3,129,388 |
| C_R2 | 441/504 / 15 | 8.27 / 2,965,579 | 445/504 / 11 | 8.92 / 3,075,160 |

C_R2 is the most promising by this position suite; it is not yet a strength winner. A new fully evaluated, independent 515-position holdout suite was not found in `_n5-check/tests`, `_n5-check/docs`, or the recovery artifacts. Do not treat the 504 sample as an independent holdout or as an Elo estimate.

### Export/parity hashes

- B export `.../training/B/B-final.bnn`: SHA-256 `f1b90868bf426c2082c38e85d5444ee33cf447e1782cf2b2aa264cd5823a5fbd`; Q3 common-validation pack differs from B's original training manifest, which is reported separately in `training/B/q3-common-validation.json`.
- C export `.../training/C-targeted/runs/C-calibrated/C-calibrated.bnn`: SHA-256 `f02c24523092c14f14f199ced2878520100dd2c85aed1f2c67879b9d1c0232e6`.
- C_R2 export `.../training/C-targeted/runs/C_R2-calibrated/C_R2-calibrated.bnn`: SHA-256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`.
- Q3 export grid max absolute difference: B 1.000092 cp, C 1.000141 cp, C_R2 1.000144 cp. Engine cross-checks: 0/6 mismatches for each. QAT was enabled; the plain PTQ gate is not binding.

## Historical cases, kept as diagnostics

Do not use any single historical case as the sole network-selection rule. Scores below are from the existing 1.5M/5M-node checks; the complete per-case console output is preserved in the prior Codex session and summarized in `build/n5/recovery/N5-priority-acceptance-20261212.json`.

- A/WDL15: TroutBot chose `f7f5` at 1.5M and avoided it at 5M; Ray-bot chose `b6a5` at both; COS8ys26-43 chose `d2d4`. The frozen package also records SoloBot-34, SoloBot-54, and McDonalds1955-72 results in `docs/V0.5/N5-RECOVERY-W39.md`.
- B: TroutBot `f7f5` at 1.5M, avoided at 5M; Ray-bot `b6a5` at both; COS8ys26-43 `d2d4`; quick DB dev 9/10, holdout 1/1.
- C: TroutBot `f7f5` at 1.5M, avoided at 5M; Ray-bot avoided `b6a5` at both budgets. Historical DB scan was skipped after the wrapper's primary screen identified the 1.5M Trout miss.
- C_R2: TroutBot `f7f5` at 1.5M, avoided at 5M; Ray-bot `b6a5` at both; COS8ys26-43 `d2d4`; quick DB dev 9/10, holdout 1/1.

## Active direct A comparison

- State: `_n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.jsonl`.
- Log: `_n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.log`.
- PGN: `_n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.pgn`.
- Runner: `_n5-check/tools/sprt.py`.
- Reproduce from workspace root: `python _n5-check/tools/sprt.py --candidate _n5-check/build/n5/n5.exe --baseline _n5-check/build/n5/n5.exe --cand-opt EvalFile=_n5-check/build/n5/recovery/training/C-targeted/runs/C_R2-calibrated/C_R2-calibrated.bnn --base-opt EvalFile=_n5-check/build/n5/recovery/N5-WDL15-TB-offline/wdl-15.bnn --cand-opt Threads=1 --base-opt Threads=1 --cand-opt Hash=16 --base-opt Hash=16 --cand-opt OwnBook=false --base-opt OwnBook=false --cand-opt "Move Overhead=0" --base-opt "Move Overhead=0" --tc 3+0.03 --concurrency 1 --max-pairs 500 --min-pairs 30 --elo0 -10 --elo1 0 --alpha 0.05 --beta 0.05 --openings _n5-check/tools/openings/balanced_8ply.txt --state _n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.jsonl --pgn _n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.pgn`.
- Paired colors, `claim_draw=False`, one thread per engine, same binary and hash, H0 âˆ’10 Elo vs H1 0 Elo (non-inferiority), alpha/beta 0.05. Stop on first valid boundary; cap 500 pairs = 1,000 games. If H0 or the cap is reached without H1, retain A.

## Next actions for Claude

1. Let the active SPRT reach a valid boundary or the 500-pair cap; log W/D/L, LLR, Elo/CI and forfeits. Do not start another CPU-heavy task during it.
2. Select C_R2 only if H1 is accepted; otherwise retain A/WDL15. Keep C's Ray result as a positive diagnostic, not as evidence of overall superiority.
3. Package the selected network alongside the frozen Syzygy binary and local table path; verify hashes and UCI loading. Do not tag or deploy.
4. After the SPRT completes, test TM07 (dynamic time management) as a separate patch: ignore mate/TB scores, activate only after sufficient completed depth, use eval drops â‰¥40 cp, PV switches and aspiration fail-low, preserve the hard deadline, and leave fixed-node searches unchanged.
5. Then test GuardKingPressure and the three threat-awareness components separately. No production datagen or further NNUE training is authorized.
6. Publish status updates to `docs/V0.5/N5-NIGHT-STATUS.md` every 15 minutes on the development branch. Keep `main` untouched.

## Resource snapshot

At 23:18 MEZ the only test load was the one-pair SPRT; no training, data generation, or other test runner was active. The bot engine and its Python wrapper had zero CPU delta in an 8-second sample. Windows overall CPU counters were inaccessible to the sandbox. RTX 4070 sample: 2% utilization, 1,613 MB used, 47.5Â°C, 9.72 W of 200 W. GPU is idle for this CPU test.


