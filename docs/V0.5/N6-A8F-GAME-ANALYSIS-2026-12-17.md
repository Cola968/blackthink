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
