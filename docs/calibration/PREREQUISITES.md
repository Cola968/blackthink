# Elo calibration — prerequisites and status

**Update 2026-12-07 (Codex independent calibration):** six exact public reference releases built, CCRL Blitz anchor rows obtained, and the 24-game pilot completed. See [RUNBOOK.md](RUNBOOK.md), [reference_pool.json](reference_pool.json), and [PILOT-20261207.md](PILOT-20261207.md). The fixed-sample 100-game initial measurement finished and passed the independent PGN audit: V0.4-seeq `8b3ed66` **1908.4 Elo [1802.0, 1994.7]** at 5+0.05, self-measured experimental CCRL-Blitz-anchored estimate (not official CCRL). Full record: [report](../test-logs/calibration/v04-seeq-20261207/REPORT.md). The previous 2026-12-06 description below is historical, not current status.


**Status (2026-12-06): NOT RUN. No calibrated Elo exists for any Blackthink version.**
Every number in this repository labelled "Elo" comes from paired matches between Blackthink
builds (relative, same pool). None is CCRL-calibrated.

## Two different things
| Term | Meaning | Who can produce it |
|---|---|---|
| **Self-measured CCRL-calibrated strength** | Blackthink is played against reference engines whose CCRL Blitz rating is known; the result is projected onto the CCRL scale with `tools/calibrate.py`. Depends on our time control, hardware, openings and opponent pool. | this project |
| **Official CCRL rating** | Listed on computerchess.org.uk after CCRL testers play the engine under their own conditions. | CCRL only. Blackthink has none. |

Results of the first kind must always be written as "self-measured, CCRL-calibrated", never as
"CCRL rating".

## What is missing (blocks the calibration)
1. **Verified reference ratings.** The CCRL site (`computerchess.org.uk`, `www.computerchess.org.uk`)
   is blocked by this environment's network policy (HTTP 403 from the agent proxy), and the owner
   declined to open it for this session. Without the list I cannot confirm a rating, the list
   date, or whether CCRL tested the same engine version we run. Ratings are never filled in from
   memory.
   *To unblock:* either allow those two hosts, or provide the CCRL 40/2 (Blitz) rows for the
   chosen engines (name, exact version, Elo, ± error, games, list date) and the page URL.
2. **At least five unthrottled reference engines, installed.** Only Stockfish 16 is installed.
   `apt` offers `ethereal-chess` 12.00, `fruit` 2.1, `glaurung` 2.2, `fairy-stockfish` 11.1 and
   `gnuchess` 6.2.7, but installing them was refused by the permission system in this session, so
   they are not present. (GNU Chess speaks the xboard protocol and would need an adapter or
   `popen_xboard`.) Whether each *exact* version appears in CCRL Blitz is unconfirmed (see 1).
   Installing packages needs the owner's go-ahead; downloads from other hosts would also need
   network permission. Third-party engines are used as separate binaries only; licences must be
   recorded in `docs/calibration/opponents.json` (AGENTS.md).
3. **Opponent strength gap (risk, not a blocker).** Unthrottled engines like these are probably
   far stronger than Blackthink. Scores near 0 % carry almost no rating information and widen
   the CI. A pilot run decides whether the pool is usable; engines that score < 5 % or > 95 % are
   flagged by `tools/calibrate.py`. Limiting opponent strength is *not* allowed here (task
   requirement: unthrottled), so a weak result may require a different pool, not a different method.

## Prepared and tested
- `tools/gauntlet.py` — gauntlet runner; paired openings, identical conditions for every
  Blackthink version, raw data in `games.jsonl` + `games.pgn`, resumable.
- `tools/calibrate.py` — logistic maximum-likelihood Elo, 95 % bootstrap CI (opponent games and
  CCRL error both resampled), one decimal. **Refuses to print any Elo** unless every opponent has a
  `verified: true` rating with source URL, list date and matching engine version, there are >= 5
  opponents and >= 100 games per version. Tested with a synthetic fixture (kept outside the repo):
  correct refusal on bad input, plausible output on good input. The fixture's data generator
  was crude, so the test covers the plumbing, not statistical accuracy.
- `docs/calibration/opponents.template.json`, `ratings.template.json` — forms to fill in.

## Plan once the prerequisites are met (not before the V0.3 campaign has finished)
1. Install the engines, record `uci` id/version and licence; verify each against the CCRL list.
2. Pilot: 10 pairs per engine for V0.2 only; drop engines scoring < 5 % or > 95 %, keep >= 5.
3. Gauntlet: V0.2 (`e036501` build) and final V0.3 (same binary used in the campaign) against every
   opponent, 10+0.1 s, Hash 16, 1 thread, `tools/openings/balanced_8ply.txt`, same openings for
   both versions, >= 100 games per version (50 pairs total per version is the minimum; more
   pairs narrow the CI), run with the machine otherwise idle.
4. `tools/calibrate.py` -> publish raw data, PGN, command lines, hardware, versions, results in
   `docs/test-logs/calibration/`. Report both versions with one decimal and 95 % CI.
