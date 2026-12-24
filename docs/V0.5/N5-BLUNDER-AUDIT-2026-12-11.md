# N5 blunder audit — stage 1 and stage 2 (2026-12-11)

Tools: `tools/n5_blunder_audit.py` (stage 1, no engine), `tools/n5_blunder_isolate.py` (stage 2), `tools/n5_blunder_db.py` + `tools/n5_blunder_regress.py`
(shared blunder database and release gate), engine diagnostics in `claude/n5-search-port` (05964a8): `DiagNoNMP`, `DiagNoLMR`, `DiagNoTTCut`,
`DiagVerifyAcc` + `accmismatch` (all default off; `bench 8` with N4b-B1 stays 483,675 nodes).

## Stage 1 — all 221 saved games

Detectors on own moves from the engine's own `[%eval]` notes: eval loss ≥ 200 cp (not from an already lost position), hung piece (the opponent's
actual reply wins ≥ 200 cp net by static exchange, own capture credited, position not already ≤ −500), squandered win/draw, creeping decline,
missed/overlooked mate, draw thrown. Rates per 1000 own moves by build (source/net). Result file: `n5-experiments/blunder-audit-stage1.json`.
Moves proven objectively draw-preserving by independent tablebase evidence (`tests/fixtures/vidbot_tablebase_wdl.json`, research/vidbot-tablebase-evidence
5e7f6fe) are exempt and listed under `tb_exempt` (e.g. `b1=Q+` in iZ6BfQmN) — they are not blunders.

| build (src/net) | games | eval_loss /1000 | hung_piece /1000 | creeping /1000 |
|---|---|---|---|---|
| ec6316c / B1 (live) | 19 | 33.9 | 9.1 | 4.1 |
| 3810cd8 / B1 | 43 | 32.6 | 7.6 | 5.7 |
| c75c056 / frozen N4 | 96 | 29.4 | (see json) | 2.9 |

Small samples; differences between builds are not significant. The detector is deliberately generous (sacrifices count as "hung" when the reply
captures); stage 2 decides what is real.

## Stage 2 — 94 candidates, staged budgets 100k / 1M / 5M, N4 and B1 (A3 follows once its tests are done)

| class | count |
|---|---|
| not_reproduced (current engine agrees with / avoids the historical move) | 73 |
| depth_limited (gap < 100 at 100k but ≥ 150 at 1M/5M, or shrinking with depth) | 14 |
| eval_disagreement (nets differ ≥ 250 cp, or classical vs NNUE) | 5 |
| search_pruning (one switch removes the gap) | 2 |
| bug_confirmed (incremental ≠ full-refresh accumulator, illegal result) | **0** |

* Accumulator verification (`DiagVerifyAcc`): 0 mismatches in every reproducible case — no incremental-update defect.
* Of 11 candidates from the live build (ec6316c/B1) 9 are not reproduced; one (AconcaguaBot ply 64 `Nd4`, position already −222) shrinks 173 → 70 → 26 cp from
  100k to 5M nodes and halves without null-move pruning: limited depth, not a bug (a pruning switch alone proves nothing); one (neryba ply 61) is depth-limited.
* Only 4 candidates are stable current-engine disagreements at 1M and 5M with the same best move; all four come from the frozen-N4 build (c75c056/ae2d213b),
  already replaced. They joined the shared database (`tests/data/n5_blunder_db.json`, 11 entries, 10 dev + 1 holdout; every third game by hash is holdout).
* The blunder candidates against VidBot, HyperDalix and BarbaBrancaBot reduce to: VidBot 4 candidates (one tablebase-exempt); HyperDalix/BarbaBrancaBot: no
  candidate passes the filters (the eval drops happen from already lost positions or in time trouble).

Conclusion: no reproducible code defect in the current engine; remaining losses are depth/strength-limited against 2700–3000 opponents. Standing gate:
`n5_blunder_regress.py` (quick tier, 1.5M nodes) for every release candidate.
