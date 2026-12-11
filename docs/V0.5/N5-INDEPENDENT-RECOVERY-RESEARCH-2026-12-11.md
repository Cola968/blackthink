# Blackthink N5: independent deep research and recovery plan
Date: 2026-12-11. Scope: source inspection, public bot games and external methods. No Windows execution, GPU job, live deployment, foreign training labels, or Elo claim.

## Evidence and limits
- Live artifact as reported: ec6316c + B1, activated 11:33 CET. Progress report at 75b83be1c427ee07955ed7a94f3acfa0889c3d46, docs/V0.5/N5-PROGRESS-2026-12-11b.md.
- B1 vs N4 +125.3 relative Elo in a reported match. H512 original data vs N4 +21.3 (SPRT inconclusive), vs B1 -98.1 fixed 100k and -122.0 timed. Width and label provenance confounded; do not sum gains.
- Blunder report at same commit: 94 candidates, 73 not reproduced, 14 depth-dependent, 5 eval disagreement, 2 search sensitivity, 0 confirmed invariant violations. Only 11 live-build candidates. This does not certify search correctness.
- Public Lichess API snapshot: bullet 2214/64 games, blitz 2200/66, rapid 2372/49, classical 2417/10 provisional. From returned public rated PGNs, 35 completed games started after 11:33 CET (mixed time controls, per-game build not independently verified): <2300 8W/1D/2L; 2300-2599 1W/1D/5L; 2600-2799 0W/0D/2L; >=2800 1W/0D/14L, sole win jMsG1yxW by opponent timeout. No evidence of 3000 online strength. API: https://lichess.org/api/user/Blackthink ; https://lichess.org/api/games/user/Blackthink?max=40&rated=true&clocks=true&opening=true . Sample not a formal rating estimate. Rating scales must remain separate.

## P0: make diagnostics trustworthy
Source baseline 05964a8ed01ca1deb933ad37e94de76ef3fb774a.
1. search.cpp:232: qsearch TT cutoff ignores DiagNoTTCut; patch 3779637d73c346d6a0decfee2bfd6c30f20bb9b3.
2. search.cpp:490-503: DiagNoLMR skipped for fractional LMR. Same patch. Both flags default off; neither patch is a strength fix. Regression fixtures b7b81392f2fb3dedf3074c4f62ff50d1c0442eda. Not built/run on Windows or Linux here; no push CI runs found. Verify default-off benchmark parity and actual tests before integration.
3. At 75b83be tools/n5_blunder_isolate.py:113 reconstructs FEN only, and :47-48 also loses history; preserve exact PGN move prefix, UCI budgets, cold/warm hash, full hash identities. Existing research/n5-loss-replay-correctness and research/n5-isolation-resume-guard are prior work; reconcile rather than duplicate.
4. isolate.py:117 triggers switches on max gap at any budget, :121 runs at 1M, :85 marks sensitivity if switch gap <gap/2 even if original 1M gap was already below gap/2. Only compare same budget with meaningful baseline gap, report sensitivity rather than causality. Confirm two root moves using matched forced searches and score bounds, not raw unrestricted-vs-restricted score gap alone. Require net load and option acknowledgment; no silent classical fallback.
5. Stage2 candidates() only eval_loss/hung_piece. Include gradual loss cases and time trouble in separate strata, e.g. cQNax9CI, F17K4MFz; these are not automatically bugs. Retain matched non-loss controls.
6. n5_blunder_regress.py:16-19 FEN-only, no reset before restricted search, pass only move inequality despite documented margin; separate objective rule/tactics gate from subjective move preference. Use full history and same budget. One holdout position is inadequate; freeze new games by group before analyzing results.
7. Risk requiring reproducer, not proven playing defect: position-only TT entries may mix halfmove/repetition histories. Test same board differing halfmove counter/history at warm vs cold TT. Prior safety-port results must be reconciled, not blindly adopted. Check singular exclusion with RFP and no alternative moves in experimental paths. Test root stop at deterministic nodes.
8. Add slow exact minimax oracle (same leaf evaluation, same terminal rules) and nonselective alpha-beta/PVS at depth 1-4; test bounds, both mate signs, stop, PV legality, hash and accumulator make/unmake. Test each selective switch independently; divergence alone is not proof of bug. 300-1000 seeded positions, 10k integer parity positions, 50-100 stop injection cases; suggested budgets, not completed tests.

## P1: labels, calibration and closed self-teacher loop
Use B1 incumbent. Do not start overlapping GPU training. Current A3/WDL runs finish or fail normally.
- Freeze source/pack/checkpoint manifests, per-game split and label provenance. For WDL verify actual known/unknown outcomes, sign, score transform and separate true/adjudicated outcomes. Existing WDL chain byte-26 coverage is not a raw game provenance audit. Compare same final epoch; verify export/load/quantized reference. In Blackthink lambda is WDL weight (verify trainer semantics); do not copy Stockfish's opposite convention.
- 200k nested stratified positions rescored at 2k/8k/32k (8.4B nodes total) to compare score/move stability by phase. Matched compute screen: 1.6M x 2k, 400k x 8k, 100k x 32k each 3.2B nodes. Use same background, position sampling and exposure; deeper labels vs more coverage. Estimate wall time from measured datagen throughput.
- Isolate B1 teacher effect with same exact positions, original vs replacement labels, equivalent sampling and seed. Include reweight-only control if B1 oversampled appended positions. Cross width H256/H512 with same labels only after data gain confirmed; equal nodes then equal time.
- Pilot self-generated balanced opening families and asymmetric own-engine 7k/3k (color-swapped) to increase decisive/defensive variety; compare uniform baseline, keep genuine WDL provenance. Measure unique positions, transposition groups, phases, score distribution, rejection, draw rates and label agreement. No foreign labels or weights.
- Compare integer emulator/scalar/AVX2 exactly; float vs quantized error tails; static evaluation scale calibration by phase and search counters before tuning RFP/LMR/aspiration.
- Promote a teacher only on independently confirmed time-controlled gain; fresh data from accepted teacher, not continual self-reinforcement of unverified candidates.

## P2: search and deployment
- Run already queued LazyLegal/History/Correction/NodeTM tests on actual B1 base; earlier LazyLegal +97 is not transferable (v5 has different generator). Avoid broad patches. TT and correctness gates first. Use matched fixed nodes to distinguish tree vs speed, STC then LTC, predeclared pentanomial SPRT. Combine only accepted options and retest union. Confirm vs multiple frozen anchors, no foreign labels.
- Lichess per-ply telemetry: game ID, complete move prefix, source/net hash, actual UCI go clocks and budget, nodes, completed depth, score and bound, PV, active games, process uptime, queue delay, network timings; distinguish opponent timeout from won positions. Compare 1 versus 3 active bot games offline with matching hardware/time budgets; preserve one reserved human slot and do not interrupt live matches. Do not manipulate opponent selection/rating. Bullet, blitz, rapid separate.
- Current bot clock overhead 350 ms vs previous 2000, UCI 30 ms, no ponder. Verify per-ply actual allocation, early-game time consumption, depth-1 fallbacks and time left on losing moves. STC/LTC no simultaneous training, no unknown process termination.
- Complete existing Syzygy implementation, validate WDL+DTZ and rule-50 from local 3-5 piece set; offline no-TB vs TB and exact small-endgame gate. Do not expect tablebases to repair middlegame.
- Release gates: verified hashes and config; zero illegal moves/unexplained parity failures; exact-rule regression; fixed-node parity where applicable; independent timed gain/noninferiority; mixed opponent gauntlet; actual deployment telemetry.
- Rating milestones: verify local calibration with uncertainty, then externally confirm 3000 before targeting 3100/3200 in the same pool. Lichess Glicko-2 ratings are separate. No deadline or guaranteed gain.

## Primary sources and developer experience
- https://official-stockfish.github.io/docs/fishtest-wiki/Creating-my-first-test.html
- https://official-stockfish.github.io/docs/fishtest-wiki/Fishtest-Mathematics.html
- https://official-stockfish.github.io/docs/fishtest-wiki/Fishtest-FAQ.html
- https://official-stockfish.github.io/docs/nnue-pytorch-wiki/docs/nnue.html
- https://github.com/official-stockfish/Stockfish/issues/5899 (stalemate/razoring)
- https://github.com/official-stockfish/Stockfish/issues/6642 (aborted search / MultiPV)
- https://chessprogramming.org/Graph_History_Interaction
- https://chessprogramming.org/Perft_Results
- https://github.com/AndyGrant/Ethereal/releases/tag/v14.00 (own-teacher iteration)
- https://github.com/Yoshie2000/PlentyChess (self-distillation, self-generated data)
- https://github.com/Yoshie2000/PlentyChess/releases (measured STC/LTC)
- https://talkchess.com/viewtopic.php?start=460&t=79049 (Leorik selfplay bootstrapping struggles)
- https://talkchess.com/viewtopic.php?start=20&t=84777 (Zevra, hash/search adaptation)
- https://talkchess.com/viewtopic.php?start=110&t=83309 (Patricia datagen quality and duplication)
- https://github.com/jhonnold/berserk/releases
- https://github.com/gab8192/Obsidian (credits external data; not own-data-only exemplar)
- https://lichess.org/faq
- https://github.com/lichess-bot-devs/lichess-bot/blob/master/lib/engine_wrapper.py
- https://lichess-org.github.io/api/
Developer claims are not independently certified ratings. No third-party code or training labels copied. Parallel research response resp_ac7aaef2-aca7-4c65-b58b-2a6a1cf7eafb, Exa and Firecrawl public research used in synthesis.
