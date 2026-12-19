# Blackthink DNA – research project plan (2026-12-19)

Status: **plan only, no measurements yet.** Nothing in this file is a result. Priority: Gen12/Gen13, King Mirroring and release tests come first; the analysis starts only after
overlap study phase A and the quiet-night listening test have finished, runs at BELOW_NORMAL priority, single thread, and pauses under memory pressure.

## Goal (owner)
A distinctive engine: aggressive, dynamic, creative (Kasparov-inspired: controlled sacrifices, initiative, exceptional endgame precision) – **without any loss of real playing strength**.
Strength stays the primary goal; no artificial aggression, no material discounting, no deliberately weakened search, no foreign nets/labels/data.

## Phase 1 – inventory and style of the existing engines (read-only)
Data (targeted directories only, streamed, never an unbounded recursive search of the workspace):
- `gen2-run/sprt/*.pgn` (61 files, 27 MB: fixed-node and 3+0.03 matches between neighbouring generations, candidate vs baseline), `gen2-run/queue6/*.pgn` (10+0.1, A11W vs A10W),
  external-calibration PGNs (`calib-night-*`, `gen2-run/external*`), N5.1 / A8F reference matches (`blackthink-publish/_references`), Lichess games if stored.
- Selfplay data (`gen2-run/sp-auto-*`) are **positions only** (32-byte records + games.tsv: index/result/plies/termination), not games: usable for game length, termination and result statistics per generation,
  not for move-level style.
- Known limits of the PGNs seen so far: moves only – **no engine evaluations, no net/version tags** (file names carry candidate/baseline); openings are from the balanced 8-ply set, i.e. opening *preference* outside the book is only visible after ply 8.
  Engine identity per game is therefore taken from the file name / SPRT state and recorded as such.
Output of the inventory: table file → engines/nets, TC or node limit, openings, games, complete-game vs positions-only, sample size per generation.

## Phase 2 – reproducible style profile (`tools/n6_dna_profile.py`, to be written)
Streaming, incremental (per-file result cache, resumable), memory capped, python-chess only. Every metric is computed per engine side (not per game), with Wilson/bootstrap intervals and n.
Metrics available from moves alone (**class A, reproducible without engine**):
castling side and timing; pawn storms (pawns advanced next to an enemy-castled king, g/h and a/b files); queen-trade ply and share of games with early trade; piece activity proxies
(mobility, squares attacked in the opponent half, king-zone attacks per move via python-chess attack maps); space (pawn advance, controlled squares per side); material trajectory and
**material-down duration**; game length, draw/decisive rate, termination types; opening diversity beyond book (distinct moves at plies 9-16, entropy); endgame conversion (games entering K+R/pawn endings
with material edge: converted vs drawn vs lost); defence (results from material-down or later-evaluated-worse positions).
Sacrifice detection, three tiers (labelled in the data, never merged):
1. *candidate*: a move after which the mover is ≥1 pawn (≥3 for pieces) down in material **after a 4-ply exchange resolution** (all captures settled by simple static exchange).
2. *sustained*: the deficit is still ≥ threshold after 8 further plies (rules out short recapture combinations / zwischenzug).
3. *compensated*: sustained and the mover scores ≥ draw on the game result, or mate/large material swing follows (long-term compensation proxy; **uncertain** – result is also affected by strength differences).
Forced material loss vs voluntary sacrifice cannot be separated from moves alone (the alternative moves' values are unknown). Separating them needs engine evaluations of the alternatives
(**class B**, deep re-analysis) – **not started without resource-manager approval**; a small, budgeted sample (e.g. a few hundred sacrifice candidates at a fixed node budget by the frozen champion)
is proposed only as a later step. Until then all sacrifice numbers are reported as "candidates, voluntariness unverified".
Controls: opening set, colour, opponent (same pair across generations where it exists), TC / node budget; metrics are only compared inside the same stratum; strength differences are shown beside every style number
(a stronger side wins more, converts more – this is not a style).

## Phase 2b – does the selfplay pipeline strengthen or weaken the style?
Per generation (A8F → A10W → A11W → A12 candidates): same style metrics on selfplay-derived statistics that exist (game length, termination, result distribution from games.tsv; position-level proxies from
sampled .btd positions: material imbalance share, king-exposure, queen presence) – compared with the match-play profile. Hypothesis to test, not a finding: fixed-node selfplay with a score-only target
(λ 0) rewards material-safe lines and shortens games; if the profile shows fewer sustained sacrifices per game across generations, the pipeline dampens dynamism.

## Phase 3 – research concepts (hypotheses; none is allowed to change the champion)
1. Style-weighted training data: re-weight positions by *measured* dynamism of the position (e.g. static/dynamic eval gap, king-zone attacks, material imbalance with compensation outcome), with the score label untouched.
2. Targeted sampling of high-quality dynamic positions from our own selfplay (those where the deeper search disagrees with the shallow one but the result confirmed the sacrifice).
3. Controlled move preference at stable evaluation equality (tie-break among moves within a few cp, search-side, default off) – never a bonus that changes the score of a move that is worse.
4. Phase-dependent style control (opening/middlegame vs endgame): style only where the position is not decided; endgames stay precision-first.
5. Optional separate style net (never replacing the main net; used only as a tie-break input).
6. Preservation across generations: track the style profile as a regression metric per generation, alert when it drops while strength stays equal.
Acceptance of any later style candidate (both required): (a) strength vs the unchanged engine under the usual SPRT/TC policy – no loss; (b) the targeted style metric moves outside its confidence interval in the intended direction.

## Resource and data rules
No competing load with Gen12/13, King Mirroring, release tests or the quiet-night profile; analysis runs only in free windows, ≤1 thread, memory limit (hard cap, pause on low free RAM),
results cached incrementally under `gen2-run/dna/` (new directory; existing reference data never modified); no foreign nets, labels or training data; Stash/other engines only as opponents already present in our own match PGNs.
Report: `docs/research/BLACKTHINK-DNA.md` with machine-readable measurements (`dna-metrics.json`) and a style-profile chart – written after the data exist; every statement is tied to a number with n and interval or marked as a hypothesis.
