# E076 / CS-AG03-QAC-20261225 remote proof, fail-closed BLOCK

## Actual execution
2026-12-25 UTC. Existing authorized private 2-core/8GB/32GB Codespace expert-space-waffle-5vx94r4x5v963pr7, host codespaces-41ae6c shell 1772 start 19:50:24Z; build3176, synthetic retry5066, dependency5167, SEE rerun5420, NNUE retry5687/5689/5695, OFF comparison5804. All job PIDs absent at 19:55:33Z; git status porcelain empty. Conditional shell printed NATURAL_NOT_STARTED_NNUE_BLOCK at19:55:18Z; NO_NATURAL_FILES independently verified. GitHub explicitly confirmed Codespace stopped shortly after19:55:33Z, before20:00Z. Personal zero hard cap verified pre/post ($0.00/$0.00, usage blocked); before resume $0 billable, $0.33 consumed and $0.33 discount; 120 included core hrs ~$10.80 less $0.26 used, 15GB storage ~$1.05 less $0.06 used. No new account, costs, publication, games, remote raw transfer, main merge, PC, or Claude NodeTM.

## Exact pinned material / profile
Original 39f631be163c849088ffe4aa9b77fdf59b7fd0fe; QAC candidate 218b6f510bc993aff941ba52a3150d7bfe32f885; own recovered Gen13-c0 (recovery cb5dd1d2ac8a6a1b344435c5b70192291a6a405a) SHA256 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96 verified. MAX-A2 profile coordinator supplied from day25-expansion/fresh-pilot/screen.cpp setup() and dense-half-fuse/driver.cpp: PawnHist1 ContHist1 CaptHist1 BadCaptOrder2 IIR1 TTEval2 Razor1 LmrAdapt1 LmrHist1 HistPrune1 FutLmr1 Singular1, all other pinned defaults (NodeTM0), Hash64, single-thread direct search. Original built separately in CMake Release, -O3 -mavx2 -mbmi2; candidate clean Release same plus BT_AG03_QAC_DIAG. Actual original engine SHA f26f8ba619fe890a0ba6e3d147b73985f3ed68964bbe1171bf6588c020f923f5, candidate a25bfbe52a787ab5c6634d9dbd2b840dae2497b765a5cc8770a8b4e9c13463e2. For copied CTest source only, prepend <sstream> to files with "#define private public" (GCC13 compatibility), no production code modification.

## Results
- Independent clean original and candidate engine builds successful; candidate all targets built. Registered 12 ordinary CTests (resource tests explicitly disabled). 10 initially pass: perft, search, parse_root_trace, search_trace_compare, futility_check, uci, nnue_kb, nnue_mirror, tt_halfmove, n6_correctness. SEE initial dependency failure (no chess module); isolated cached official python-chess 1.999 / chess 1.11.2 successfully installed into scratch, SEE retry 1/1 PASS, total 11 distinct ordinary CTests passed.
- Remaining nnue CTest initially timeout40s; retry at150s timed out 150.10s, actual CTest exit8. Partial output confirms multiple prior NNUE checks including scalar/AVX2 update/refresh parity, EvalFile load/fallback, invalidation and fixed-depth determinism but final full test incomplete. Baseline/candidate test_nnue.cpp, nnue.cpp and evaluator.cpp byte-identical; timeout is not evidence that the patch is incorrect or that the suite passed. No exception.
- Synthetic proof rerun 36809 checks PASS. Initial command provided BASE not BASE/src, corrected to required path; run_synthetic.sh exit0. Ordinary and diag syntax-only confirmations. Actual UCI lists QuietAttackContext spin default0 min0 max1, set ON with exact own H512 file loaded; readyok and legal bestmove d2d4.
- Frozen 24 unique public technical positions before any results: six public common perft FENs and three deterministic legal quiet children (lexicographically first, middle, last) each. Derived children retain one prior position key, no asserted full game history or holdout membership. Both compiled panel generators exact byte parity, SHA256 47f7167c03f3435ef4a3c34145de01c7470486c76d71815f9aa86cfa60bd6f7b. 
- Original and candidate OFF actual MAX-A2 24×50000 fixed nodes per arm, 1,200,000 visited per arm, complete bestmove, score, depth, nodes, legal PV all 24/24 EXACT, each diagnostic lane zero. Initial shell awk parser quoting error after successful runs; independent strict Python parser (actual 24/24 full data and all counter fields zero) returned PASS. No rerun or selection. No overrun; no speed claim from instrumented timings.
- Preregistered natural ON/OFF 24×200k, >=1% nonzero and >=6/24 changed observed outputs, remains UNSTARTED because NNUE gate blocked; activation unknown; cost comparison and games UNSTARTED; no Elo.

## Remote evidence SHA256 (aggregates, not raw payload transfer)
build.log a9df4934d5f2ae6fb721c86e3bde22cd2ba78bdcd50ca3f37763f9c02f1085c6
see-rerun.log 46d90fe0f6d04802c3b60cb84577a8863f8ee856da3e07a07f116560008e5896
synth.log e1ed607d98d530f6a26faacb7075f1e32856213aabc746fa23e7ad03efcc29ad
uci-on.log 793f651938ff6ef19e3be0563f7a27d4c3c4f36fc3f43c2a1cab58be1fcda77c
nnue-rerun.log 024aa54130cf1896a9d1b2560d07998b06b7b4d880a4c142b93b068401116db1
probe.cpp 10e61220a57c1a55241fa3c4d8516d7eb118502679afefa3337fc7b6486474e7
profile.hpp 4e9f28c55c84713221cc0cb8ddebc7a5c80fdf6bc2bd85bbf9651fb49ecd285c
base50.txt 30144f4519ae8205425428b290f9127a59b96a5cc64e778f3bbdb370b4e9e873
off50.txt 1ae229f34d5e9e0606a750c5bc0a3310da547f2d5c806394a13c52e8218b478f

## Decision
BLOCK_INCOMPLETE_NNUE_REGRESSION. Do not start natural diagnostics, cost or Elo tests until exact complete regression on a separately leased environment, or approved equivalent rigor retaining all checks. No change to production defaults. Keep the candidate isolated; don't promote or merge. 
