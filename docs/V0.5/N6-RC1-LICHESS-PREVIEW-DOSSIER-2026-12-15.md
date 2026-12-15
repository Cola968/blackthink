# N6-RC1 Lichess preview dossier — 2026-12-15 11:10 (Claude)

**Status: PREVIEW candidate for the owner's decision. The ≤ 8/504 gross-miss development goal is NOT met (24/504 at 25k, 24 at 12 ms). Not activated, not merged, `N6-ACCEPTANCE.json` not created.**

Candidate: packaged `blackthink.exe` sha256 d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58 (source `ce2c46a`, branch `claude/n6-correctness-rc`) + `blackthink.bnn` = H512-25M sha 38f96fad…; zip sha 82b65ae2… (`n6pilot/rc-package1`).

## Evidence (all measured on the owner's Ryzen 7 5700X unless stated, 1 thread)
| Check | Result |
|---|---|
| Bullet **60+0** (= Lichess 1+0), Move Overhead 100, vs N5.1 production exe + C_R2 (SPRT 0/+30) | H1 at pair 33; 70 games W/D/L 23/39/8, **+75.6 Elo [+30.4, +123.5]**, 0 time forfeits, 0 crashes/illegal moves |
| 60+0 vs Stockfish 19 `UCI_LimitStrength` Elo 3000 (60 games, rough external anchor – SF's limited mode is uncalibrated) | 20/31/9, +64 Elo [+3, +131], 0 forfeits; **not** a CCRL/Lichess rating |
| 3+0.03 non-inferiority vs 4e362db (both H512) | −3.0 Elo [−16.8, +10.7], inconclusive; no strength gain claimed from the correctness changes |
| Judged 504 dev gate | 24/504 (25k), 24/504 (12 ms) – same as before, gate ≤ 8 not met |
| UCI stress (2,556 abort/SMP searches, 1 and 4 threads) | 0 failures, max overshoot 1.0 ms |
| NNUE eval parity vs production exe | 0/512 differences; state fuzz 0 errors; rule/perft/search/UCI tests pass |
| Mate/draw on the package exe | TT-mate-repetition regression PASS (mate 3); halfmove 100/120 root plays Ra8# (mate 1); KB+B same colour = 0; KNN v K plays on (+742 cp, correct not to call it dead but an NNUE overestimate) |

## Known weaknesses (not hidden)
24/504 gross misses (≈ 95 % quiet reference moves per Codex' analysis); Root History and BadCaptOrder=2 screened and **not** adopted; NNUE overestimates some drawn endgames (KNN v K +742 cp; KRB v KR +430 vs judge ≈ +95); residual SEE-oracle sign differences (≈ 23 non-check cases) unexplained; mate-stop amplifies a false mate; SMP only smoke-tested; no multi-thousand-game Lichess-condition test; engine name string still "Blackthink 0.4".

## Rollback
`n6pilot/rollback-live-n4b-v5a/`: the currently live engine (n4b-v5a `blackthink.exe` sha 3140311f…, `N4b-B1.bnn` sha 0f7ad3ea…), verified to start and search; config excerpt without token; restore steps in `ROLLBACK.txt`. `automation/lichess_gate.py` additionally backs up `config.yml` before any switch.

## Proposed live settings if the owner approves (not applied)
engine dir = package folder, EvalFile = its `blackthink.bnn`, `Hash 128`, `Threads 1`, `Move Overhead 100` (the value tested; wrapper `move_overhead` 350 unchanged), no ponder, no Syzygy, no experimental options. First hours: supervised (auto-pause triggers in `lichess_gate.py` on crash/illegal move/time loss stay active).

## Recommendation
Technically sound and clearly stronger than the N5.1 and (by prior documentation) older live engines in bullet; **suitable as a supervised preview**, not as an accepted release under the stated quality gate. The activation decision belongs to the owner.
