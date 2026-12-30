# OP3700 calibration practical failure screen (read-only)

Frozen 512-game PGN SHA87d967aae0c08464cd180b4923cf4e3c6335f53250fa94b5fd073b4b191e1441,
74,963 legal plies, existing calibration EVAL_ONLY scope. 135 losses,46 wins,
331 draws. All181 decisive outcomes and162 draws were adjudicated; no full
343 play-on continuations in this artifact. Own and opponent comments have
different evaluation scales; sign interpreted as reporting engine STM based
on both colors' consistent terminal comments, not ground truth or official
CCRL. All non-book comments parsed. No engine query or new training label.

First sustained own reported <= -150cp for 3 consecutive G3 turns (diagnostic
threshold): all135 losses and20/331 draws, none of46 wins. Among losses onset
queen-present105, queenless26, low material2, early2. Only16/135 losses
reached low material (proxy sum nonpawn<=12) before adjudication; 15 terminal
low-material,44 terminal <=10 pieces,4 <=5 pieces. Thus evidence does not
support all broad losses being endgames; adjudication truncates natural
conversion and may hide late outcomes. Where existing Syzygy available,
71 games had supported <=5-men positions (4671 plies), first independent
bare-board WDL0 in70 and WDL-2 in1 for G3. TB evaluation only, no labels,
coverage limited; no inference of final actual result. 134 draws ended low
material; 22 wins ended low material (all wins adjudicated).

At threshold crossing, 56/135 loss own sharp score drop >=100cp:
35 quiet without material loss>=2 (5/331 draw controls),13 capture/check/
promotion without such material loss,8 sharp+material loss. 25/135 onset
advanced enemy passer, 14 opponent already reported >=+200 while previous
G3 >=-100. These are overlapping, outcome-conditioned screens, not causal
rates, and own score threshold selects losses by design. Avoid overclaim:
the same precise root orbit #442 loss and #123 draw with same move/score
drop demonstrates later course matters.

## Priority 1: passer/promotion and practical conversion
Case #325 G3 White vs Obsidian, round163, ply132 root
2r5/6PP/8/2p5/1kPp4/8/p4PK1/8 w - - 0 67
(10 pieces, no independent TB). G3 reported +10.57/21,0.814s,1,409,354 nodes,
opponent prior +3.33/18. Actual legal g7g8q then c8g8 capture of promoted
queen (opponent +3.46/17), then G3 -7.15/24,2,607,320 nodes; enemy advanced
passers a2 and d4. Root prior exact occurrences zero, no legal draw claim.
Score +1057 is cp not mate. Original historical PGN lacks UCI PV/abort
alignment, so cannot prove score belonged to played promotion, nor infer
optimal alternative or cause from this alone. A current fixed-depth replay
not exact original time-limited 1.409M nodes and binary provenance incomplete.
Diagnostic hypotheses: horizon/quiet promotion ordering or own label
misvaluation of promotion race/advanced passers, not asserted causal.

8 predeclared loss IDs [325,64,105,190,20,42,505,239], 4 available draw
controls [312,157,202,401]. Distinct opening path within cohort, breadth
across opponents; forced exceptional #325 and otherwise deterministic hash
selection among advanced passer onset cases. No win controls satisfy exact
sustained-negative screen. Preserve cohort and report missing controls.

## Priority 2: queen-present quiet-threat tactical defense (backup only)
8 predeclared losses [333,205,264,442,298,163,115,84], two available
queen-present quiet-sharp draw controls [123,102]. Loss#442 and draw#123 share
same exact root orbit, played move, and G3 own score drop but distinct later
reported result; do not treat as independent control. Candidate mechanism
may be search horizon/quiet-threat prediction or position evaluation, not
proven by comments. Don't broadly disable pruning.

Exact manifest SHA28bb9b308ac3f11fcb02a49098e254711859c4634a900e303c72205f0f152a0d:
all exact full prefix path and two actual move keys independently matched
against existing calibration orbit exclusion. Previous occurrence counts,
full standard history, actual legal moves, own/opponent raw comments,
cp/mate, colors and depth frozen before any new engine queries.

## Prepared bounded diagnostic (NOT EXECUTED)
run_passer_diagnostics.py SHAab067bdc3cd5924a8f31cd8261cdb57bf8963a97633434df37d9de16135053fc
requires explicit root grant after V2 switch. 12 passer cases, single
thread Hash64 cold process, exact own G3-E04 binary/network, full history.
72 fixed 20k/200k/1M queries, free versus forced actual, optional identical
G3-side onset after actual reply 200k (+12). 35M nodes cap, 210s pre-query
wall cap, outer CPU7 timeout240. Capture all raw UCI and completed move
alignment, score kind, legal PV, actual node counts; forced/free search
different trees, not ground-truth regret. New observed PV keys EVAL only.
No matrix match/pruning ablations until concrete evidence.

Additional needed artifacts: all343 complete play-on PGNs with exact
continuation root matching original PGN, engine and network SHA/config,
hardware/TC and adjudication off, raw original UCI score/PV iteration and
bestmove lines around selected roots, original engine binaries/options
(including pondering, TT sizes, time control) and exact match config/resume
logs. Holdout-protected, no teaching/training uses. Existing benchmark
calibration result remains conditional on reported adjudication and anchors.
No local compute, paid resources, engine modification or Champion promotion.
