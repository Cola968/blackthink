# N5 night status

Updated: 2026-12-12 23:22 MEZ  
Branch: `codex/n5-acceptance-w39` (remote base `8d40235`); `main` untouched.

## Active work

- One paired time-SPRT: C_R2 versus A/WDL15, `3+0.03` seconds, 1 thread, 1 pair in flight, max 500 pairs / 1,000 games, H0 âˆ’10 Elo vs H1 0 Elo, alpha/beta 0.05, `claim_draw=False`.
- Durable progress at this update: 20 pairs / 40 games; W/D/L 11/20/9, Elo +17.4 [-50.7,+86.8], LLR +0.19, zero forfeits; no decision yet. The initial mistaken `0.6+0.006`-second probe was stopped at 13 pairs after a candidate flag fall and excluded.
- No training, datagen, second SPRT, or other test process active. Do not start another CPU-heavy job until this SPRT ends.

## 504-position results

| Net | Gross misses at 25k / 12 ms | Within 50 cp at 25k / 12 ms | Median NPS at 25k / 12 ms |
|---|---:|---:|---:|
| A / WDL15 | 19 / 16 | 438 / 445 | 3.409M / 3.380M |
| B | 21 / 18 | 429 / 437 | 2.959M / 3.131M |
| C | 18 / 18 | 439 / 436 | 2.930M / 3.129M |
| C_R2 | **15 / 11** | **441 / 445** | 2.966M / 3.075M |

C_R2 is the current strongest candidate by this diagnostic suite, not a confirmed strength winner. A complete independently evaluated 515-position holdout suite was not found. Full category/depth details are in `N5_NIGHT_HANDOFF.md` and the local `_n5-check/build/n5/recovery/stats.log`.

Historical blunders are documented individually in the handoff; none is the sole selection rule. C avoided Ray-bot's `b6a5` at both node limits, but its overall 504 results do not exceed C_R2.

## Builds, hashes, resources

- Search binary bb33250: `n5.exe`, SHA-256 `694076e667baa2789d6d9b23a6947d1bd777a626183d79d8e7ca419e105af09e`.
- A/WDL15 net: SHA-256 `62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19`.
- C_R2 net: SHA-256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`.
- Existing Syzygy binary: SHA-256 `6f8896a2e91d2990db3543f39e27ec35cec9d72b52e5d6f0173c961bc75aabd9`; tables at `..\syzygy-345`.
- CPU usage counter access was denied by sandbox. Bot engine and wrapper showed zero CPU delta over 8 seconds; only SPRT engines were active. RTX 4070 sampled 2%, 1,613 MB, 47.5Â°C, 9.72/200 W.

## Next

1. Finish the current SPRT at a valid boundary or 500-pair cap; if open/negative, retain A.
2. Package only the strongest sufficiently confirmed network with the already tested Syzygy binary; verify hashes and UCI loading.
3. Then begin TM07 as a separate time-management patch; no overlapping CPU job.
4. Claude continues GuardKingPressure/threat-awareness/search follow-ups and N6 preparation. No tag, release, or Lichess deployment.


