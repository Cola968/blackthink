# N7 search candidates: test plan (2026-12-20, Claude resource owner; Codex branch `codex/n7-advanced-search-20261220` @ 6fde27f1)

Goal: measure real Elo of Codex' implemented options instead of accumulating untested code. One option at a time, same binary + same net (Gen13 c0) on both sides; 0.6.0 stays frozen.

## Stage 0 - build / regression (DONE 18:19-18:30, run by Claude as lease holder, results in `gen2-run/codex-window/result*-6fde27f1263f.log`, baseline comparison `result-base-81a32c7.log`)
- Build of the branch: `blackthink.exe` and 12 test binaries OK; **`test_search` does NOT compile**: `tests/test_search.cpp:127,242` use `s.pawn_hist_` but the member is `pawn_history_` (src/search.hpp:228) -> ctest `search` NOT RUN. => runtime TT regression (negamax path) therefore still unverified.
- ctest: perft, parse_root_trace, search_trace_compare, futility_check, sprt, nnue_kb pass; `uci` FAIL (2: "engine identifies itself as Blackthink 0.4", "bestmove carries a ponder move"), `see` FAIL (1 of 632 captures, c6f3 on `1r6/p2pq3/2b3k1/8/2P2pPR/P4N2/3PP3/RNB1KB2 b Q - 1 23`: reference -20, engine 310), `nnue` TIMEOUT at 120 s (machine under load). Whether uci/see failures are pre-existing is answered by the 81a32c7 baseline run (see result file).

## Stage 1 - default parity + speed (next free minutes)
- Parity: candidate exe with all options 0 vs release 0.6.0 exe: identical bestmove/node counts on the 20 equality FENs (`gen2-run/release-test/eqcheck.py`). Any difference = the unconditional ProbCut/TT-bound fix changed default search -> that change must be an option or be tested as its own arm.
- NPS: only in an exclusive window (diagnostic, cpu_tc); not during selfplay.

## Stage 2 - fixed-node SPRT screening (AUTOMATIC: `tools/n7_search_screen.py`, running)
Setup: 25k nodes/move, concurrency 4 (cpu_fixed 4 units, runs next to Gen14 selfplay 8 workers), 6000 distinct generated 8-ply openings (`n7/openings-rand8-6000.txt`: fixed-node search is deterministic, so openings must not be reused), SPRT H0 0 / H1 +5 Elo, alpha=beta=0.05, max 3000 pairs. Order = expected value / cost:
1. CorrHist=1  2. ContHist=1  3. PawnHist=1  4. LowPlyHist=1  5. CaptHist=1  6. ProbCut=1
Dependent arms (only after the parent reached H1): ContHist4 (baseline ContHist=1), CorrHistMode 1/2/3 and CorrExcl (baseline CorrHist=1).
Estimated time per arm: 0.55 pairs/s at 4 units -> up to 90 min (max 3000 pairs); H1/H0 earlier. Realistically 3-5 arms before 22:20; the queue pauses 22:20-09:20 (night profile) and continues automatically.
Fixed-node limits: no time-management/NPS effect measured; speed costs of a feature are invisible here.

## Stage 3 - confirmation (arms with H1 only)
Independent opening set (balanced_8ply_confirm + new seed), repeat fixed-node; then TIME CONTROL 10+0.1 vs identical baseline with the same net, EXCLUSIVE (cpu_tc), >=400 pairs, forfeits 0 -> day window 2026-12-21 09:20+. NPS measurement in the same window.

## Stage 4 - combinations
Only after single-arm confirmation: combine confirmed arms (one combined vs baseline test); never add Elo across arms.

## Decisions / reporting
Every result goes into `docs/V0.7/SEARCH-SCALING-CAMPAIGN.md` (Codex) via the coordination file (measured/untested separated). Failures -> Codex immediately (this file).
