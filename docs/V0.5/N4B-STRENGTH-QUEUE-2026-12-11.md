# N4b strength queue — owner priority update, 2026-12-11

Status: planning only; supersedes earlier experiment priority lists. No launch, active-queue edit, live deployment, merge to main, network change or training change is authorized by this document.

## Start gate
- Finish the currently running external calibration and A3/WDL experiments without interruption. Keep n5_label_arms.py parked.
- Consolidate the quality release: PR #41–#43 and commit 898d1e2; review and port as needed (do not blindly merge divergent branches). Require applicable regression suites and Windows/UCI/NNUE verification. Syzygy qualification must include the independent oracle where applicable; keep tablebases disabled in search-strength matches.
- Freeze source/build, N4b-B1 network SHA-256, UCI options, hardware/time settings, openings and adjudication. Earlier N4 results are not N4b-B1 evidence. Do not start a second Lichess bot or interrupt ongoing games.
- Run one isolated candidate at a time; only a reproducibly accepted arm enters the next baseline. Keep a clean pre-stage baseline for cumulative comparisons.

## Ordered queue
| Order | Candidate | Qualification |
|---|---|---|
| 1 | Futility Pruning | Reuse existing candidate. Prior N4 result +65.9 Elo after 240 games (CI +33.6 to +99.4; LLR +2.31, below +2.94 acceptance). Revalidate on frozen N4b-B1. |
| 2a | Move ordering: bad captures below killers | Separate good/bad captures by SEE; preserve hash move and promotions. Test tactical and ordering regressions, measure cost. |
| 2b | Continuation History | Single independent arm; record any required HistGravity dependency and match it in both control and candidate. |
| 2c | Capture History | Separate arm; do not bundle with 2a/2b. |
| 3a | History-dependent LMR | Reuse existing option; isolate history dependency. |
| 3b | Improving-dependent LMR | Test separately; no aggressive LMP. |
| 4 | PR #44 QSeeChecks | Default 0. First reproduce the negative-SEE Qxg7# fixture red/green. Require option-off parity, qsearch node/depth and timing diagnostics, and time-based SPRT; tactical success alone is insufficient. |
| 5 | PR #36 Lazy SMP | Verify thread safety and single-thread parity on the consolidated release; compare same hardware allocation at equal wall time, prevent oversubscription. |
| 6 | NNUE/search margin calibration | SPSA on RFP and Futility after qualifying those features. K approximately 200 middlegame vs 400 endgame is a calibration hypothesis to verify on own held-out data, not a proven universal scale or a direction to change network format. Validate phase-dependent margins separately on unseen openings. |
| Deferred | Correction History | Earlier N4 point estimate -34.9 Elo after 40 games, wide CI [-121.5,+47.6]. Move to end; no first-priority test and no conclusion of proven harm. |

## Acceptance and reporting
- One logical change per PR. No foreign labels or weights. Own frozen net and own teacher data only.
- Each arm: focused regression test, full applicable suite, identical option-off bench where applicable, paired STC then independent LTC time-control confirmation. Fixed-node diagnostics distinguish search quality from speed, but cannot alone accept QSeeChecks or SMP.
- Pre-register SPRT H0=0/H1=+10, alpha=beta=.05, paired openings, separate technical losses and report W/D/L, pentanomial counts, LLR, Elo estimate and CI. Inconclusive is not a pass. Confirm on disjoint opening set; no selecting a winner from test noise.
- Use exclusive test resources; do not interrupt active calibration, training or live games. Preserve rollback. Main remains unchanged.
- 3000 Elo requires an independent calibrated opponent pool and defined time control, not addition of internal Elo estimates.

Sources: [N4 Futility log](https://github.com/Cola968/blackthink/blob/claude/search-n3-s5/docs/test-logs/v0.5/sprt-n4/N4_Futility_10p0.1.txt), [Correction History log](https://github.com/Cola968/blackthink/blob/claude/search-n3-s5/docs/test-logs/v0.5/sprt-n4/N4_CorrHist_10p0.1.txt), [PR #44](https://github.com/Cola968/blackthink/pull/44), [PR #36](https://github.com/Cola968/blackthink/pull/36).
