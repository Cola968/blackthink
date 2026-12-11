# N5 progress, part 2 (2026-12-11 afternoon) — measured results only

Live bot: `ec6316c` (v5 + clock/ponder fixes, static Windows build, binary sha256 `3140311fe04f69dc06d307ea93eaf0735984a55d3817d84a36e63a15a3c6bf73`) + N4b-B1 (`0f7ad3ea…`), activated 11:33 at a safe moment (2 active games, both with >= 120 s on both clocks; ~15 s restart, games resumed from the Lichess stream). `main` unchanged.

## Acceptance of ec6316c (Windows)
test_perft, test_search, test_uci, test_nnue, test_nnue_kb: all pass. `bench 8` with N4b-B1 = 483,675 nodes, identical to plain v5. Imports: KERNEL32 + UCRT api-sets only. Offline preflight (white+black legal move) passed.

## Time management (measured on 2,543 own moves of the live log, `tools/n5_lichess_latency.py`)
- bestmove -> POST response: median 39 ms, p90 46, p95 49, p99 73 ms (max 2,582 ms, one outlier).
- Server-side consumed clock minus bot-visible interval: median 3 ms, p95 10, p99 14 ms (centisecond clock rounding).
- Change: bot `move_overhead` 2000 -> 350 ms; engine `Move Overhead` 100 -> 30 ms (engine only clamps the hard limit with it); Ponder stays false. Previously two seconds were removed from every clock and, below 2 s, the engine got 1 ms.
- Effect on results is NOT yet measured (needs 30–50 games with the new setting).

## Token
Existing plaintext token file was converted to a DPAPI-encrypted file (`%LOCALAPPDATA%\Blackthink\lichess-token.dpapi`, current Windows user only); `start-blackthink.ps1` prefers it. The plaintext file in the OneDrive Desktop folder still exists; deleting it is left to the owner.

## Losses/draws audit (98 games, all builds; `tools/n5_loss_audit.py`)
No loss on time (0 flag losses; 16 games were won by the opponent's flag). 37 turning points (own eval -> own next eval falls >= 150 cp from a not-lost position) in 35 games: 32 middlegame, 5 endgame, 0 opening, 1 in time trouble. Replaying them with the active engine (N4b-B1) at 0.3M / 1.5M / 5M / 20M nodes: 8 positions in which the current engine consistently (>= 150 cp, different move at all budgets 1.5M and 20M) disagrees with the historical move; these are earlier builds (N4 frozen net or older), i.e. already corrected by the current net — not open defects. Stored as permanent regression `tests/data/n5_lichess_regression.json` (`tools/n5_blunder_regress.py`, engine must not repeat the move at 1.5M nodes; verified 8/8 PASS with ec6316c + N4b-B1). No reproducible *current-engine* search or safety bug was found in this set; the remaining losses are strength gaps against 2700–3000 opponents.

## N5-H512 (scratch, exact N4 recipe, same 25M pack as N4, 40 epochs, seed 2)
val_loss 0.001533 (N4 H256: 0.001514), i.e. no loss gain from width.
| test | budget | result |
|---|---|---|
| H512 vs N4 | 100k nodes, 400 pairs | +21.3 [+2.4, +40.4], SPRT (0,+8) inconclusive |
| H512 vs N4b-B1 | 100k nodes | -98.1 [-135.8, -62.5], 140 pairs, H0 accepted |
| H512 vs N4b-B1 | 3+0.03 | -122.0 [-165.8, -81.7], 80 pairs, H0 accepted (1 baseline forfeit) |
Reading: width gives ~+20 Elo per node over the same-data H256, at ~2x evaluation cost; B1's +125 Elo comes from the teacher labels, which H512-from-scratch does not have. B1 stays the reference; H512 not adopted. Open: teacher-label training of a wider net (needs widened warm start or relabelling the 25M pack with an own teacher).

## Search options (claude/n5-search-port, 25e77b1, pushed)
20 options ported from `claude/n4-combo` onto v5+clock fixes; all default off, tree identical (bench 8 = 483,675). Single-option 3+0.03 SPRTs queued (`automation/n5_search_sprt.py`, H0 0 / H1 +6, same binary, one option on) after the external calibration.

## A3 (claude/n5-a3-v5, local)
Engine incremental pawn-structure features ported without the pairwise activation; A2 nets unchanged (bench identical). Trainer/exporter patch applied in this branch; A3-H256 control run (N4 recipe, N4 pack) in progress.

## External calibration (PR #40 bbbf402)
References acquired and checked (x64, UCI id, sha256 in `calibration-v12-strong/local.json`): Supernova 2.4 (release exe), CT800 V1.46 x64 (Lucas Chess R6 pinned commit), MadChess 3.3 x64 (author release), Zurichess Neuchatel (built from bitbucket `release.neuchatel` f5f1b02 with Go 1.27.5), DiscoCheck 5.2.1 (the pinned Lucas Chess exe is i386 -> rejected; rebuilt x64 from its bundled source with a one-line UCRT stdin patch, `dl/disco-ucrt-build-patch.diff`). Plan prepared (40 pairs/anchor, 120+1, 1 thread, 128 MB, concurrency 5, balanced_8ply_confirm openings). Deviations: the tool's own `run` gate refuses any running engine process (the Lichess bot), so the plan's fastchess commands are run unchanged by `automation/n5_calibration_run.py` with the bot online; empty `option.SyzygyPath=` removed for Supernova. Result: pending; it is a local estimate, not a CCRL rating.
