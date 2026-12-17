# N6 A8F / A6F external games: analysis (work in progress, no Elo claim)

Data: `artifacts/n6-a8f-games/` — all 1200 PGNs (600 A8F + 600 A6F, 10+0.1, 1 thread, 64 MB, 50 colour-swapped pairs per opponent) and the SPRT logs. The PGNs carry **no clock (%clk) and no engine search logs**; only moves, result, termination. Search logs of the opponents/Blackthink were not recorded, so move-time use cannot be reconstructed from this data.

## Step 1 — structure of the results (PGN statistics, proven from the files)
- **Every loss of A8F and A6F (all 6 opponents) ended by checkmate**; no time forfeits, no illegal moves, no adjudication. So the engine does not lose on the clock; it loses on the board.
- Games are long: mean length of losses 148-185 plies (74-93 moves) vs Sonnet/Opus/Fable/Stash. Even vs Fable (80 losses) the mean is 148 plies. Short collapses are the exception (minimum 93 plies vs Fable, 99 vs Opus); the typical loss is a slow deterioration, not an opening blunder. (Inferred from length only; confirmed/refuted by the Stockfish scan below.)
- Draws: A8F vs Sonnet 41 (23 threefold, 14 fifty-move), vs Opus 26, vs Fable 19. Fifty-move draws mean no progress was made in a long game (one side could not convert, or could not make progress while holding).
- Colour: A8F losses vs Fable 36 as White / 44 as Black, vs Opus 30/36, vs Sonnet 20/33 (Black worse vs Sonnet; small samples).
- A6F vs A8F same opponent: Opus 57 -> 66 losses, Fable 73 -> 80 (plus 1 win), Sonnet 59 -> 53, Stash 37 59 -> 52, Stash 30 14 -> 9 losses. Intervals overlap everywhere (100 games each): the internal self-play gain does not show against the LLM engines, and Opus/Fable are nominally worse.

## Step 2 — Stockfish scan (pending, single core, fixed nodes, started after the Codex window)
Per-move loss of every Blackthink move, phase of decisive swing, error positions with FEN / played move / best move. Results will be added here with `analysis/scan-*.jsonl`.

## Status of hypotheses (nothing proven yet beyond Step 1)
- Hypothesis (unproven): internal gains come from self-play lineage fit (net trained against its own predecessor's distribution) and do not transfer to engines with different search/style.
- Hypothesis (unproven): fixed-node internal tests (25k) overstate gains relative to 10+0.1 vs engines with higher NPS/deeper search; Blackthink searches ~2.0-2.6 Mnps with H512 at depth 13-14 in ~250 ms (measured from the startpos probe, single position).

## Step 3 — clock use: Blackthink spends far less of its clock than the reference engine (proven by arithmetic of the code; effect on strength NOT yet measured)
Source facts: Blackthink RC1 `Search::run()` (`src/search.cpp`, commit ce2c46a): soft = t/30 + 0.75*inc; an iteration is not started once elapsed >= soft/2 * scale (NodeTM/TM07 default off, scale 1). Fable v14 FINAL (`source/snapshots/2026-11-10_1436_v14_k1_FINAL/src/search.cpp` l.100-124, 770-778): soft = t/26 + 0.85*inc; stops at soft * node/stability/fall scales (~1). Measured on A5: first move at `go wtime 10000 winc 100`: depth 13-14 in 240-266 ms (matches soft/2 = 204 ms + iteration end).
Deterministic simulation `tools/analysis/tm_sim.py` (budget rule only, 80 moves, scale factors 1.0):

| Rule | 10+0.1 total spent / left at move 80 | 3+0.03 total spent |
|---|---|---|
| Blackthink RC1 | 12.6 s of 18.0 s / 5.4 s unused | 3.8 s of 5.4 s |
| Blackthink TMStopPct=100 | 16.6 s / 1.4 s | 5.0 s |
| Fable v14 soft rule | 17.2 s / 0.8 s | 5.2 s |

So at the same clock Fable's rule spends ~36 % more thinking time over a game and ~2.3x more on the first moves; RC1 leaves about 30 % of the clock unused in this model. Internal tests (both sides same rule, or fixed nodes) cannot show this. Candidate: `TMStopPct` / `TMMtg` (branch `claude/n6-search-candidates`, 12c315a, defaults = RC1). Test plan (tomorrow, needs CPU): A8F `TMStopPct=100` vs `TMStopPct=50`, 10+0.1 and 3+0.03, paired, SPRT [0,15]; then vs the same external engines. Not claimed: any Elo gain.

## Step 4 — structural differences vs Fable v14 (source facts, `search.cpp`; effect unknown)
- Fable reduces **noisy moves** (separate `lmrTable[1]`, `lmrNoisyBase/Div`, `lmrCapHistDiv`); Blackthink LMR applies to quiet moves only (`quiet && !killer`), captures are never reduced.
- Fable LMR has ~10 context terms (not-improving, cutnode, TT-PV, PV, check, killer, TT-noisy, history); Blackthink: depth/move table, PV -1, optional history/improving/cutnode terms (all off by default).
- Fable futility/history/SEE pruning use `lmrDepth` (reduced depth), Blackthink uses raw depth (`depth <= 6`).
- Fable correction history = pawn + two non-pawn + continuation; Blackthink CorrHist off by default; earlier V0.4 test of its simple CorrHist: not positive (documented).
- Fable staged move picker separates good/bad noisy moves (SEE threshold from move score); Blackthink: MVV-LVA, bad captures in noisy stage unless BadCaptOrder.
- Fable ProbCut, IIR/hindsight style terms active; Blackthink ProbCut/IIR/LMP/Singular default off (earlier tests: not adopted or forfeits).
All of the above are *differences*, not demonstrated causes.

Opus 5.5 FINAL_nn13 (`search.cpp` l.803-815, 876-897) confirms the same pattern: soft = (t + frac*inc*(mtg-1) - overhead*(mtg+2))/mtg with mtg = 25, hard = min(5*soft, 0.25*avail + 0.5*inc); stop when elapsed >= soft * f, f = (1.25 - 0.08*stable) * score-drop terms * node-share factor (0.6..1.5) — i.e. about 1.0x soft, not 0.5x. Both reference engines therefore spend roughly twice the per-move budget Blackthink RC1 does at the start of a game. (Sonnet's `StopFracPct=70` is the closest to RC1 but still 0.7x of a larger soft budget.)
