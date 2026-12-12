# N5 night status

Updated: 2026-12-13 00:13 MEZ  
Branch: `codex/n5-acceptance-w39` (remote base `8d40235`); `main` untouched.

## Active work

- One paired time-SPRT: C_R2 versus A/WDL15, `3+0.03` seconds, 1 thread, max 500 pairs / 1,000 games, H0 −10 Elo vs H1 0 Elo, alpha/beta 0.05, `claim_draw=False`.
- After daemon restart: the original runner had continued briefly; a duplicate resume was stopped immediately. Its two overlapping duplicate pair-index records (171 and 172) were dropped by the runner's built-in JSONL loader; the first durable record for each index was retained. No runner is duplicated now, and the checkpoint has resumed from the 174 unique completed pairs. This technical interruption is documented; no other experiment ran concurrently.
- Current durable state: 175 pairs / 350 games; W/D/L 81/193/76, pentanomial [5,45,73,44,8], Elo +5.0, 95% CI [−18.1,+28.1], LLR +0.72 (bounds −2.94,+2.94), zero forfeits. **INCONCLUSIVE; test continues.**
- No training/datagen or other CPU-heavy test is running. TM07 is prepared as a separate unbuilt, default-off patch and will not be built until this SPRT ends.

## 504-position results

| Net | Gross misses at 25k / 12 ms | Within 50 cp at 25k / 12 ms | Median NPS at 25k / 12 ms |
|---|---:|---:|---:|
| A / WDL15 | 19 / 16 | 438 / 445 | 3.409M / 3.380M |
| B | 21 / 18 | 429 / 437 | 2.959M / 3.131M |
| C | 18 / 18 | 439 / 436 | 2.930M / 3.129M |
| C_R2 | **15 / 11** | **441 / 445** | 2.966M / 3.075M |

C_R2 leads on this diagnostic suite, but is not a confirmed strength winner. A complete independently evaluated 515-position holdout suite was not found. The 504 suite is not an Elo or independent-holdout result. Category/depth details are in `N5_NIGHT_HANDOFF.md` and local `_n5-check/build/n5/recovery/stats.log`.

Historical blunder positions remain diagnostic; no candidate is excluded from a single position. C avoided Ray-bot's `b6a5` at both node limits, but does not exceed C_R2 on the suite.

## Builds, hashes, resources

- Search binary bb33250: `n5.exe`, SHA-256 `694076e667baa2789d6d9b23a6947d1bd777a626183d79d8e7ca419e105af09e`.
- A/WDL15 net: SHA-256 `62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19`.
- C_R2 net: SHA-256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`.
- Existing Syzygy binary: SHA-256 `6f8896a2e91d2990db3543f39e27ec35cec9d72b52e5d6f0173c961bc75aabd9`; tables at `..\\syzygy-345`.
- CPU total counter remains unavailable in this sandbox. At the last process sample, the restored single SPRT had its two `n5` engines active; no second heavy task was observed. GPU sample at 00:02: 1%, 1,569 MiB, 44.10°C, 5.33/200 W. No GPU work is active.

## Next

1. Continue the deduplicated SPRT to a valid decision or 500-pair cap; if open/negative, retain A.
2. Stage the qualified network with the already tested Syzygy binary, preserving frozen artifacts; verify hashes and UCI loading.
3. Build and function-test TM07 after the SPRT; run a separate time SPRT only if basic tests pass.
4. Claude owns GuardKingPressure/threat-awareness and N6 prep; avoid file/CPU overlap. No tag, release, or Lichess deployment.
