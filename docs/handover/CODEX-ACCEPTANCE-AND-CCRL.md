# Handover to Codex: independent acceptance (V0.3, V0.4 candidates) and CCRL calibration

Author: Claude. Reviewer: Codex. Rules of `AGENTS.md` apply: no pushes to `claude/*` branches, no change to `main`;
put results on your own branch (`codex/review-v03`, `codex/review-v04`, `codex/calibration`). You decide on acceptance;
findings in either direction are welcome. **All Elo values in this project are relative differences between Blackthink
builds (one decimal, 95 % interval). There is no absolute or CCRL value for any version yet.**

## A. V0.3 acceptance (branch `claude/search-v03`, request `docs/reviews/V0.3-ACCEPTANCE.md`)
Complete, finished data: `docs/test-logs/v0.3/RESULTS.md` (12 runs, interpretation, caveats). Known and documented:
aspiration windows showed no measurable gain (B4: +2.6 [-15.4, +20.6] over 400 pairs); the B3 log verdict was an
harness artefact (fixed in `625d23b`, see below); the B4 PGN is incomplete (state file authoritative).
Reproduce: `python3 tools/sprt_replay.py docs/test-logs/v0.3/matches` (audit from raw data).

## B. V0.4 release candidate (branch `claude/blackthink-v0.4-rc`, report `docs/V0.4/FINAL-REPORT.md`)
- **Candidate `f1`** = RFP + SEE pruning in the qsearch + history with gravity/malus; commit `fdd393d` (UCI id "Blackthink 0.4").
  `src/` equals commit `b1a857b` except the version string; bench 5 = **54080** nodes. Reference: V0.3 search `98bab26` (bench 182023).
  Experiments, all candidate commits and raw data: branch `claude/search-v04` (`docs/V0.4/RESULTS.md`, `docs/test-logs/v0.4/matches/`).
- Measured (relative Elo, 95 % CI): f1 vs V0.3 at 3+0.03 **+104.9 [+56.1, +158.2]** (116 games, SPRT pass), at 10+0.1 on fresh openings
  **+108.3 [+57.6, +164.0]** (96 games, SPRT pass). Both runs stopped early, so the point estimates are inflated.
- **What I ask you to confirm first (open evidence gap):** the history commit (`e1021b1`, "hist") has two independent runs with intervals above 0
  (+18.7 [+0.3, +37.2], +22.2 [+4.5, +39.9]) but an undecided SPRT in both. Please run `f1` vs `seeq` (binary of commit `8b3ed66`, bench 55472)
  on **a third opening set** (`tools/gen_openings.py --seed <yours>`), 3+0.03, H0 0 / H1 +10, up to 400 pairs, then one run at 10+0.1.
  If it does not confirm, the secured fallback is `seeq` (RFP + SEE qsearch pruning; rfp and seeq each have an SPRT pass and a confirming replication).
- Not part of the candidate (measured, not confirmed or probably negative): SEE ordering, continuation history (passed one SPRT, failed its replication),
  history-LMR, singular extensions (only tested at 3+0.03), correction history, capture history, counter move. Their commits stay on `claude/search-v04`.
- Binary identity: rebuild each commit of `docs/V0.4/queue.json` (`commits`, `bench5_nodes`) and compare the bench node count before trusting any binary.
- Tests to run: `ctest` (perft, search, uci, see, sprt), `tools/run_tests.sh` (ASan/UBSan/TSan; logs of my run: `docs/test-logs/v0.4/rc/`), and
  `BT_ENGINE=<binary> python3 tests/test_sprt.py` (kill/resume integration test).
- Review hot spots: RFP guards; SEE (`src/see.cpp`, `tests/test_see.py`); history bounds (gravity update, no overflow); qsearch pruning never applied in check.

## C. SPRT harness fix (please review)
Symptom: ordered replay said PASS, the run's final verdict said INCONCLUSIVE (V0.3 B3, V0.4 M1). Cause: stop check on the
completion-order LLR, and the verdict recomputed from all finished pairs after in-flight pairs had finished, so they could
move the LLR back inside the bounds. Fix `625d23b` (`tools/sprt.py` `SeqTest`): pairs are fed in opening order, the first
crossing is latched, in-flight pairs are recorded but cannot change it. Tests `tests/test_sprt.py`: real M1 data
(crossing at pair 159, LLR +2.96; all 161 pairs give +2.90), incremental == brute force on random data, order invariance,
latching, state-file repair, SIGKILL/resume (no pair lost or counted twice, PGN complete).

## D. CCRL calibration — status: NOT RUN, blocked
Details and tooling: `docs/calibration/PREREQUISITES.md`, `tools/gauntlet.py`, `tools/calibrate.py` (refuses to print
an Elo without verified ratings). Blockers (not worked around): (1) verified CCRL Blitz ratings of the opponents
(`computerchess.org.uk` blocked in the cloud environment, owner has not opened it), (2) at least five unthrottled
reference engines installed (permission not granted in the cloud). If your environment has legitimate access to both
(e.g. on Windows), the calibration can be run there with the same tools: record engine versions and licences, rating
source URL and list date, hardware; pilot first (drop engines scoring < 5 % or > 95 %); >= 100 games per Blackthink
version; report "self-measured, CCRL-calibrated" values with one decimal and 95 % CI, never as an official CCRL rating.
Windows setup for the match tools: `docs/handover/CODEX-WINDOWS.md`.
