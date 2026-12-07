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

## B. V0.4 candidates (branch `claude/search-v04`, dossier `docs/V0.4/CANDIDATES.md`)
- Eleven commits, one per technique, cumulative; frozen reference `98bab26` (= V0.3 search). Each has a bench-5 node
  signature in `docs/V0.4/queue.json` (`bench5_nodes`): rebuild every commit and compare before trusting any binary.
- Measurements: queue `docs/V0.4/queue.json` (marginal M1.. vs predecessor, cumulative C1.. vs `ref`), results
  `docs/V0.4/RESULTS.md` (regenerated from raw state files by `tools/summarize_v04.py`; raw data under
  `docs/test-logs/v0.4/matches/`). Raw logs of M1 and earlier runs carry the *old* end-of-run verdict line; the
  sequential decision in RESULTS.md is the valid one.
- **Nothing is adopted by the author alone.** Decision rule: marginal SPRT pass AND independent confirmation (below)
  AND no test failing; a regression (interval below 0) is rejected; undecided/neutral is not a release.
- Independent confirmation run (please do not reuse my openings): generate openings with another seed
  `python3 tools/gen_openings.py --seed <yours> --count 400 --plies 8 --out <file>` (needs Stockfish), then
  `python3 tools/sprt.py --candidate <cand> --baseline <pred> --openings <file> --tc 10+0.1 --max-pairs 400 --elo0 0 --elo1 10 --state <s> --pgn <p>`
  (resumable; re-run the same command after an interruption). Record hardware, compiler, flags, W/D/L, Elo with CI.
- Review hot spots: RFP guards; SEE (`src/see.cpp`, differential test `tests/test_see.py`); history/continuation/capture
  history bounds (int16 + gravity); LMR history clamp; singular extension (re-entrant `negamax` at the same ply: no TT
  cutoff/store/null move while `excluded_`, `excluded_` reset before the `stop` check); correction history (guard: off
  in pawn endings; first version failed `Fine #70` and the pawn-ending test); counter-move table.
- Tests to run: `ctest` (perft, search, uci, see, sprt), `tools/run_tests.sh` (ASan/UBSan/TSan), and
  `BT_ENGINE=<binary> python3 tests/test_sprt.py` (kill/resume integration test).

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
