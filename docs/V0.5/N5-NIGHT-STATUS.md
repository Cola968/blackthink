# N5 night status

Updated: 2026-12-13 01:59 MEZ  
Branch: `codex/n5-acceptance-w39`; `main` untouched.

## Current decision and completed test

- A / WDL15 remains the selected N5 network. Candidate C_R2 had the best 504-position diagnostic score, but its direct paired time-SPRT versus A finished at the 500-pair cap without a decision; no new net has adequate game-strength evidence to replace A.
- Completed test: same bb33250 binary, one thread and 16 MB hash, C_R2 versus WDL15, paired colors/openings, `3+0.03`, `claim_draw=False`, H0 −10 Elo vs H1 0 Elo, α=β=0.05, 500 pairs / 1,000 games.
- Result: W/D/L 218/552/230; pentanomial [21,131,210,115,23]; Elo −4.2, 95% CI [−18.2,+9.8], LLR +0.16 (bounds −2.94,+2.94), zero forfeits. **INCONCLUSIVE.** Keep A.
- The durable state was checked after completion: 500 lines, 500 unique pair indices, zero duplicates. The daemon restart briefly produced two duplicate indices during a duplicate resume; the duplicate runner was stopped, its two redundant rows were dropped by the harness loader, and the original results were resumed. The final state is clean.
- No training/datagen or other CPU-heavy work is active. TM07 is a default-off source patch, unbuilt. Do not start its build until the confirmed test is fully ended (it is ended now).

## 504-position diagnostic screen

| Net | Gross misses at 25k / 12 ms | Within 50 cp at 25k / 12 ms | Median NPS at 25k / 12 ms |
|---|---:|---:|---:|
| A / WDL15 | 19 / 16 | 438 / 445 | 3.409M / 3.380M |
| B | 21 / 18 | 429 / 437 | 2.959M / 3.131M |
| C | 18 / 18 | 439 / 436 | 2.930M / 3.129M |
| C_R2 | **15 / 11** | **441 / 445** | 2.966M / 3.075M |

C_R2 leads this diagnostic suite, but the result is not an Elo estimate. A complete independently evaluated 515-position holdout suite was not found. Historical blunder positions remain diagnostics, not standalone net-selection gates.

## Selected artifacts and UCI check

- Search binary bb33250: `_n5-check/build/n5/n5.exe`, SHA-256 `694076e667baa2789d6d9b23a6947d1bd777a626183d79d8e7ca419e105af09e`.
- Selected network A/WDL15: `_n5-check/build/n5/recovery/N5-WDL15-TB-offline/wdl-15.bnn`, SHA-256 `62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19`.
- Syzygy-enabled engine: `_n5-check/build/n5/recovery/N5-WDL15-TB-offline/blackthink.exe`, SHA-256 `6f8896a2e91d2990db3543f39e27ec35cec9d72b52e5d6f0173c961bc75aabd9`; external tables at `..\\syzygy-345`.
- Fresh UCI handshake confirmed `EvalFile loaded: hidden 256`, `SyzygyPath loaded`, and `readyok` with Threads=1, Hash=16, OwnBook=false, Syzygy50MoveRule=true. The adapter is an experimental root-only probe; do not describe it as a complete in-search Syzygy implementation.
- A/WDL15 remains selected; no candidate package, tag, or deployment is activated.

## Resources and next work

- Six-second process deltas after the SPRT: no `n5` engines or other heavy test workers; only unrelated low activity. GPU: 0%, 1,565 MiB, 42.23°C, 4.47/200 W. CPU total counter remains inaccessible, so no whole-system percentage is claimed.
- Next: build and run functional checks for TM07 in isolation; if they pass, assess a separate clock-SPRT. Then consider GuardKingPressure/threat-awareness as separate hypotheses, without overlap. Claude owns those follow-ups/N6 preparation. No NNUE training, production datagen, release tag, or Lichess deployment.
- Full paths, candidate provenance, TM07 patch notes and test artifacts are in `docs/N5_NIGHT_HANDOFF.md` and the local `_n5-check/build/n5/recovery/` tree.
