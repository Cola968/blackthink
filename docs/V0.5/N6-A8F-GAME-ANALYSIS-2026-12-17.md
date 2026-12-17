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

## Step 2 result — Stockfish scan of all 600 A8F games (Blackthink moves only, 8,000 nodes, Threads 1; scripts `tools/analysis/`, data `artifacts/n6-a8f-analysis/`)
Caveats: 8k-node Stockfish is a noisy judge; only Blackthink's moves are scored (opponent move quality not measured); evals capped at +-1000 cp; "blunder" = loss >= 150 cp from a position with eval >= -150; "turning move" = first Blackthink move after which its own eval is <= -150 and never again >= -50.

**Proven from the data (A8F vs Sonnet / Opus / Fable, 199 losses):**
1. **The losses are slow slides, not tactical collapses.** Losses without a single >=150 cp blunder before the turning move: Opus 63 of 66, Fable 68 of 80, Sonnet 43 of 53 (Stash 37: 35/52, Stash 33: 22/32).
2. **The slide starts in the opening/early middlegame.** Median evaluation in games that are later lost (cp, Blackthink POV, move 9/12/15/20/25/30/40): Fable -1/-8/-25/-55/-96/-151/-386; Opus -7/-22/-23/-66/-90/-149/-350; Sonnet -22/-23/-34/-56/-87/-216/-366. In drawn games it stays within about +-10 cp for 50 moves. So a steady loss of roughly 5-8 cp per move from about move 10 on, passing -150 around move 30.
3. **The decisive turn is a middlegame event with most material on the board.** Turning moves by material phase: Fable 51 open/mid (>=50 points), 23 mid/late, 6 endgame; Opus 46/11/9; Sonnet 30/12/11. Median turning move number 27 for all three LLM engines; median eval before the turn -106..-114 (already clearly worse). The first single move with >=50 cp loss comes at median move 17.5-19.
4. **Few large single errors:** 17-18 blunders (>=150 cp) in 53-80 losses per LLM opponent; moves are mostly quiet (Fable 14 quiet / 4 captures, Opus 14 / 2, Sonnet 11 / 5) — i.e. positional or deep-tactical quiet moves, not hung pieces to a capture.
5. **Against weaker opponents the pattern differs:** vs Stash 30, A8F wins 60/100 and its blunders appear mostly inside won games (37 blunders in 60 wins, 19 of them endgame — conversion inaccuracies that did not cost the result); vs Stash 33 the losses' turning move comes later (median move 33); vs Stash 37 median 39.
6. **Draws:** not-held/not-converted analysis: vs Sonnet 16 blunders in 41 draws (8 endgame) — conversion/defence errors; vs Fable only 3 in 19.

**Not established (hypotheses, each needs a test):**
- H1 (time): RC1 uses ~0.5x the per-move budget of Fable/Opus (Step 3). A slow slide with median first 50 cp loss at move ~18 is compatible with insufficient search effort per move, but also with a weaker evaluation. Test: TMStopPct 100 vs 50 (matches), then re-measure the slide.
- H2 (evaluation quality in quiet middlegames): the quiet-move nature of the errors points at NNUE judgement of positional features (pawn structure, piece placement, king safety), not tactics. Not testable from these data; requires the same positions evaluated by A8F vs a stronger evaluator (Stockfish NNUE as judge only).
- H3: draws by fifty-move/threefold (A8F vs Sonnet 14+23) suggest it holds balanced positions but does not convert; endgame technique not isolated here.
- The LLM engines' pawn-structure/king-safety/technique questions cannot be answered from this scan; the 40 largest error positions with FEN, played and best move are in `artifacts/n6-a8f-analysis/a8f-error-positions-top40.csv` (diagnostic only, never training data) and `errors-a8f.json` (all 219 blunders).
- A6F scan for the A6F-vs-A8F comparison is running (results will be appended).

## Step 5 — H2 partial test: A8F's own judgement of the middlegame positions (single core, 8,000 nodes each, `tools/analysis/calib_eval.py`)
Positions with Blackthink to move at move 12-24 from the A8F games vs Sonnet/Opus/Fable, 300 random positions from games it later LOST, 300 from games it DREW (A8F net on RC1 exe vs Stockfish, same node budget, side-to-move POV, capped +-1000 cp):

| | A8F mean | Stockfish mean | A8F - SF (mean / median) | A8F > SF by 50 cp |
|---|---|---|---|---|
| later lost | -12.8 | -66.0 | **+53.2 / +44** | 44 % |
| later drawn | +47.4 | +13.1 | +34.3 / +33.5 | 37 % |

Measured: A8F rates these middlegame positions about 35-55 cp better for itself than Stockfish does, and about 19 cp more optimistically in games it goes on to lose than in drawn ones. Not established: the cp scales of the two engines are not guaranteed identical (part of the +34 offset may be scale/offset, visible also in drawn games); Stockfish at 8k nodes is itself approximate; the outcome-based selection correlates with Stockfish's own error. So this is **supporting evidence for H2 (evaluation optimism in quiet middlegames), not proof**. The relative signal (+19 cp, lost vs drawn) is small. A stronger test (needs CPU window): same comparison at equal and larger depth with a third judge.

## Prioritised list of concrete improvements (with reproducible tests, all to be run tomorrow in CPU windows; none shows a gain yet)
| # | Change | Evidence level | Test (paired, fixed seed openings, frozen RC1 exe + A8F) | Branch / status |
|---|---|---|---|---|
| 1 | Use the clock: `TMStopPct` 50 -> 100 (and `TMMtg` 30 -> 25..26) | arithmetic proof of ~30 % unused clock; strength effect unknown | A8F TMStopPct=100 vs 50, 10+0.1 and 3+0.03, 300 pairs SPRT [0,15]; then 50 pairs vs each of the 6 external engines | `claude/n6-search-candidates` 12c315a (syntax-checked only) |
| 2 | Evaluation optimism in middlegames (H2): more fresh-teacher self-play at deeper node budget and/or more draw/loss-weighted data; not a search change | partial measurement (+19..+53 cp) | candidate net vs A8F fixed-node + calibration table above recomputed with the candidate | training, tomorrow |
| 3 | LMR for noisy moves, history-conditioned LMR (`LmrHist`, `LmrAdapt`, `LmrCut` are off), LMR depth-based pruning (futility/SEE on reduced depth) | source difference vs Fable only | one-factor 3+0.03 SPRTs per switch on A8F | Codex harness / UCI options exist (`LmrHist`, `LmrAdapt`, `LmrCut`, `LmrFrac`) |
| 4 | `BadCaptOrder`, `ContHist`/`CaptHist`, `CorrHist` re-test on A8F (earlier negative results were on other nets) | source difference; previous evidence mixed | same | UCI options exist |
| 5 | Conversion / draw holding (fifty-move and threefold draws vs Sonnet 37 of 100) | game counts only | endgame suite not yet built | open |
All other items stay hypotheses until tested. No release, no merge, no Lichess.

## Step 6 — A6F vs A8F against the same opponents (same scan, all 1200 games)
| Opponent | losses A6F / A8F | losses w/o single blunder before turn | median move of first >=50 cp loss | median turning move | blunders (>=150) in losses | median eval at move 30 in lost games |
|---|---|---|---|---|---|---|
| Fable 5.2 | 73 / 80 | 61 / 68 | 18 / 19 | 28 / 27 | 18 / 18 | -156 / -151 |
| Opus 5.5 | 57 / 66 | 48 / 63 | 16 / 17.5 | 28 / 27 | 17 / 17 | -191 / -149 |
| Sonnet 5.5 | 59 / 53 | 49 / 43 | 18 / 18 | 34 / 27 | 15 / 18 | -96 / -216 |
| Stash 37 | 59 / 52 | 46 / 35 | 15.5 / 16 | 28 / 39 | 25 / 24 | -150 / -59 |
| Stash 33 | 33 / 32 | 26 / 22 | 16 / 16 | 32 / 33 | 12 / 17 | -121 / -118 |
| Stash 30 | 14 / 9 | 12 / 4 | 17 / 11 | 28 / 43 | 5 / 5 | -196 / -10 |

Reading (measured): the *shape* of the losses is the same for both nets: slide from move ~10, first >=50 cp loss around move 16-19, turn around move 27-34, 14-25 blunders in the losses of each opponent — the 200 k-game / +50-100 Elo internal chain steps changed this pattern only against the weaker engines (Stash 37/30 later turns), not against Opus/Fable/Sonnet (Opus and Fable losses even increase 57 -> 66 and 73 -> 80, within noise at 100 games). So what the internal SPRTs reward (strength against a slightly older self at fixed nodes / 3+0.03) is not the property that separates Blackthink from the LLM engines. This supports: the gap to Opus/Fable is a *systematic* middlegame disadvantage (time use, evaluation optimism, search differences) that a self-play lineage trained against itself does not close. Not proven: which of the candidate causes dominates; that needs the one-factor tests listed above.
Files: `artifacts/n6-a8f-analysis/` (scan-*.jsonl.gz for both nets, report/curves/errors JSON, top-40 CSV).
