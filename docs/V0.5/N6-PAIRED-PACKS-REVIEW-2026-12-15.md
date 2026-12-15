# Review for owner: paired 40k / 400k human packs (experimental training only) — Claude, 2026-12-15

Status: **owner confirmation pending; receipts not created; nothing trained.** Both packs contain the *same* 63,840 positions in the same order with the same game ids, splits and WDL results; only the score label differs (teacher at 40k vs 400k nodes). `pack40k` manifest sha 0bee6078…, `pack400k` d4affddd…; selection manifest and source review: Lichess 2026-08 (CC0), filter as before, PGN sha a4eecabd…; sealed holdout and all earlier suites excluded.

| criterion | evidence |
|---|---|
| 1 game split | 4,419 train / 477 validation games, overlap 0; 0 cross-split model keys (`verify_new.out`) |
| 2 source independence | Lichess human games, no BOT title/FEN/eval comments, Termination Normal, both Elo ≥ 2200; no Blackthink/self-play data; **undetected engine-assisted accounts cannot be excluded** |
| 3 holdout/suite exclusion | 0 exact/mirrored key hits against dev-504, hist-515, sealed 600, the previous training selection and the 512-position study; excluded game hashes re-verified; (new selection never saw the sealed games) |
| 4 label QC | 768-row sample re-searched by the teacher at 1M and by Stockfish 19 (control only): MAE vs teacher-1M 32.7 → **14.8 cp** (40k → 400k), ≥100 cp errors 7.9 % → 1.7 %, best-move agreement 69 % → 86 % (tactical 82 → 95 %); vs Stockfish 112.6 → 99.4 cp (evaluation bias remains). Pair stats: mean |40k−400k| 25 cp, 29 sign flips of 63,840, best move changes 25 %; 26 % tactical best moves kept. Rejected at 400k: 3,502 |cp|>1000, 1,500 mate. Self-consistency only, not independent truth |
| byte-level | packs identical outside the score field (0 differing rows); every record built from the selection FEN/wdl/game index |

Limitations: Lichess cheating risk; same-teacher/same-eval labels (no independent chess truth); the earlier ChatGPT byte reconciler (9331fbf) expects the single-label pack format and was not run on these packs — my own equivalent checks above were used; 63,840 rows is still a small pilot.

## Predeclared training design (before any result)
2×2 on identical positions: label budget {40k, 400k} × WDL λ {0, 0.25}; each arm: guarded H512 from C_R2 (256 frozen), QAT, anchor 0.25, seed 6, batch 2048, **20 epochs (~560 steps), LR 3e-4→3e-5**, same guards (not loosened). Two runner invocations (one per pack, λ pair each). Learnability diagnostic shows the setup can learn. Evaluate any guard-qualified net afterwards on the 504/515/new-holdout suites and NPS; the label-budget effect = difference between packs at fixed λ; the WDL effect = difference between λ at fixed pack.

Receipt drafts: `artifacts/n6-label400/pack*/human-review-template.json` (all flags false).
