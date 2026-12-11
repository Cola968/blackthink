# N5 teacher quality and regression probe — 2026-12-11

## Evidence, not an Elo claim
The N4b report on `codex/n4-supervisor-repair` reports two deeper own-teacher arms B1/B2 beating frozen N4 at 100k nodes (+127.0/+100.9 Elo); old-label controls A1/A2 lose (-30.5/-13.6). Original-label validation loss rose from N4 0.001514 to B1 0.0019200, i.e. about 26.8%. Old-label loss is not independent truth when labels change. The training improvement is supported by matches, but the teacher can retain systematic errors, and generalization to longer clocks and new opponents remains unproven.

## Reproduced case: pawn grab in the ChessTransformerBot game
Positions reconstructed from a screenshot, NOT verified from PGN; castling rights assumed. Do not use as training examples. Screenshot Stockfish depth-16 display shows +1.4 for White after 10.e6. With own frozen N4 H256 (`f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1`), local Linux Blackthink binary SHA256 `cce1f05b350d76479964598c251ab6e8fd75e71b310ec112b1aecc5b691f92c6`, fresh process, 16 MB hash, single thread, the unrestricted searches gave these **side-to-move** scores (Black):

| Node budget | Before 8... Qxb2 | After 10.e6 |
|---:|---|---|
| 40,000 | b6b2 +87 cp | f7e6 +136 cp |
| 200,000 | b6b2 +97 cp | f7e6 +120 cp |
| 1,000,000 | b6b2 +92 cp | f7e6 +112 cp |
| 4,000,000 | b6b2 +94 cp | f7e6 +112 cp |

The 4M searches completed depths 16 and 15 respectively (last exact completed PV). The same N4 binary finds the existing forced mate-in-16 regression `f2e1` at 4M budget. These results are a diagnostic warning of teacher/search disagreement with a displayed third-party evaluation, NOT proof that Qxb2 loses or that the network is the sole cause. The actual N4b/N5 binaries and nets are not present in this environment. No foreign labels or nets used. No training started or interrupted.

## Reproduce locally
Python 3.11+; no new dependencies. From the repository root:

```powershell
python tools/n4_position_probe.py --engine <absolute-exe> --net <absolute-bnn> --net-sha256 <verified-sha256> --cases tests/data/n4_quality_positions.json --nodes 40000 200000 1000000 4000000 > probe.json
python -m unittest discover -s tests -p test_n4_position_probe.py
```
Run once for each verified N4/N4b/N5 combination on the same engine where supported, then for each engine with the same network. Use a fresh process for every root/budget, require network-load confirmation, exact PV, log scores separately as cp/mate, record actual last iteration nodes and hashes. The known mate gate fails nonzero if the requested 4M budget misses the mate; low budgets report NOT_RUN, not PASS. Screenshot cases are observations, not hardcoded correctness gates.

## N5 quality work order
1. Preserve current H512 checkpoint; do not throw away training or deploy an untested net. Check exact architecture/feature-set (H512 alone is not A3), exporter parity on special moves, incremental/full refresh agreement, score POV and game-result POV. Audit the actual current pack, not a previous N4 pack.
2. Export recent completed Lichess PGNs and verify reconstructed positions via exact move history. Freeze a game-disjoint diagnostic holdout (including wins/draws as controls, opening/middlegame/endgame, castles, exposed kings, delayed tactics, low material). Track first large error, repeated failure motifs, clocks and termination; report distributions, not just anecdotes. Never score live human games for assistance.
3. Run this probe with deployed N4b and N5. Compare at 40k/200k/1M/4M nodes, and same wall time. Compare played root restriction to best move. Examine depth evolution, score POV, PV and own-engine search alternatives; compare less-selective search variants one at a time in isolation. If deeper search changes choice, investigate the shallow search; if same error persists across own teachers, investigate representation/labels and pruning. Neither is conclusive alone.
4. Independent training validation: use completed own-game WDL outcomes (not old or new teacher score as sole truth); game-disjoint holdout, stratified WDL Brier/log loss and calibration by phase, material, side to move and king exposure; check sample count/uncertainty. Split before selection, dedup positions and game IDs across train/validation. Avoid label-perspective mistakes, train/validation contamination and high-score filter selection bias. Report excluded mate and >1000cp rows by phase and outcome; don't silently change existing contract. Explicitly protect the holdout from targeted replay/teacher selection.
5. Only after a failure motif repeats, build a small **separate own-data** targeted replay shard using completed own games and stronger own multi-budget searches. Sample both colors, wins/draws/losses and control positions (not losses only). If a teacher is suspect, preserve outcome labels and report unresolved disagreement rather than blindly upweighting its score. Compare baseline and targeted arm with identical width, train split, compute, seeds and replay fraction. Select using independent holdout and paired matches, confirm at longer TC vs frozen N4b and stronger external pool. No foreign nets/labels; external analysis may diagnose an issue but must not supply training targets.
6. Require known rule/safety and mate regressions; no hiding correctness bugs behind aggregate Elo. Separately assess net-level performance regressions and fix search rather than hardcoding one position. No automatic release based on a single short match.

Scope: diagnostic tool and handoff, not a new qualified model. No edits to main, existing training data, live bot, or any running jobs.
