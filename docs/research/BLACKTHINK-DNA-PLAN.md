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

---
# Extension 2026-12-19 (owner order): natural move preferences among near-equal alternatives
Still **plan only**. No measurement exists yet; nothing below is a result.

## E1 – Reconstruct engine/net identity of the existing PGNs (part of Phase 1, after overlap study A and the listening test)
Sources, in order of reliability: (1) SPRT state/JSONL and the orchestrator state (`auto/state.json`, `results.jsonl`: candidate/baseline names, bnn hashes `C['sha256']`, champion at the time),
(2) match manifests / command lines in logs (`auto-*.log`, `queue6/*.out`, `calib-night-*` manifests), (3) file names (`<cand>-vs-<base>[-stc].pgn`), (4) file timestamps vs champion history.
A game gets an identity only if ≥2 independent sources agree; otherwise it is listed in a separate **"unassigned"** table and excluded from per-generation numbers.
Output: `gen2-run/dna/identity-map.json` (file → candidate, baseline, bnn sha256, TC/nodes, opening set, evidence list, confidence A/B/unassigned).

## E2 – Controlled position-preference experiment (pilot first, low priority)
Sample: reproducible set of up to 5,000 positions (seeded, recorded FEN list + selection script) drawn only from our own match/selfplay data **excluding every holdout position (504/515/sealed 600/512-study)**,
stratified by phase (opening/middlegame/endgame by material), material balance (equal / ±1 pawn / ±minor), king safety (castled same/opposite side), queens on/off, and pawn structure (open/closed by pawn count on centre files).
Engines/nets (same positions, same node budget, single thread, same hash): N5.1, H512-25M, H512-C4, earlier selfplay generations (A8F, A10W, A11W), the current confirmed champion, Gen12 only after successful validation.
Method: per position and net a fixed-node MultiPV search (analysis only) gives the candidate moves and their scores; the **independent reference value** for "near-equal" is the score of a reference engine search used strictly for analysis, never as training data
(Stash is already allowed as opponent; here only as an *analysis oracle*, no labels leave the analysis directory; to be confirmed against the data policy before the pilot). Near-equal set = moves within 10 / 20 / 30 cp of the reference best move.
Per net: which near-equal alternative it plays (its own choice at the same budget), compared with the other nets and with the reference engine's own preference. Preference features of a played move versus the other near-equal moves:
capture / quiet, sacrifice-like (static material deficit after exchange ≤ -1 / ≤ -3), check, king-zone attacks added, piece mobility/space delta, centralisation, pawn push, trade offered (queen/minor/rook), prophylactic (reduces opponent's best-reply mobility or
attacked squares), simplifying vs complicating (change in legal-move count and number of candidate moves within 30 cp). Statistic: odds ratio of choosing the feature when available, with bootstrap CI over positions (positions as the resampling unit), per stratum.
Cautions written into the report: a sacrifice is not automatically aggressive (compensation may be static), a queen trade is not automatically defensive (it may enter a winning ending); each trait is therefore reported as its own feature, and **composite "aggression" scores are not produced** unless validated against these separate features.
Resource estimate: by a small pilot only (e.g. 200 positions × 3 nets, 2 s or fixed nodes with MultiPV 6) inside a CPU window granted by the resource manager; then positions/hour and the extrapolation to 5,000 × nets is reported before anything bigger runs.
No deep reanalysis during training / selfplay / benchmark phases; never at night.

## E3 – Personality questions (answered only where data support it)
Per generation (A8F → A10W → A11W → A12): trend of each separate feature of E2 and of the Phase-2 PGN metrics, with n and intervals; separate table "same stratum only".
Questions: more aggressive or more cautious; long-term positional sacrifices (class-3 "compensated" candidates, flagged uncertain); initiative vs material; behaviour in complex positions (candidates within 30 cp, legal-move count);
recognisable own style (does a classifier on E2 feature vectors separate our nets from other engines better than chance, cross-validated by position set; reported as AUC with CI); difference to other strong engines (reference engine and the nets above);
human-type comparison **only qualitative and labelled as hypothesis** if features allow it.

## E4 – Optional telemetry for future matches (design only; default off)
Per game a sidecar record next to the PGN (`<pgn>.meta.json`, one line per game): engine exe sha256, UCI options, net sha256, TC / node limit, opening index, colour, result, termination.
Per move (cheap, from the normal search output, no extra search): depth, seldepth, nodes, score, time, PV first move. Optional PGN comments `{+0.35/18}`; this exists already in cutechess-style PGN output and costs nothing.
**No MultiPV, no additional searches during strength tests.** Near-equal alternatives are only obtained in separate offline analysis (E2) from stored FENs. Implementation would be a tool-side change (sprt.py / selfplay PGN writer), not an engine change;
it needs its own validation that results and NPS are unchanged. Proposal only; not implemented.

## Approval and data separation (owner, 2026-12-19)
Stash is explicitly approved as an independent **analysis tool for the Blackthink DNA investigation only**. It is forbidden to carry any Stash evaluation, weight, search result or move recommendation into training data,
teacher labels or NNUE training. Technical separation: all analysis outputs live under `gen2-run/dna/` (never under a pack, `pack-auto-*`, selfplay or champion directory); the training pipeline (`n6_gen2_auto.py`, `nnue_train.py`, pack builders) never reads that directory;
analysis records carry the tag `analysis_only` and Stash's executable hash. Organisational: DNA results are used for diagnosis and hypotheses only.
