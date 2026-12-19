# QA and performance tools (2026-12-19)

Python: `work\pytorch-v05-cu132\Scripts\python.exe` (needs `python-chess`). All tools are single-thread, kill hung engines, never build.

## tools/n6_qa.py - regression harness
```
python tools/n6_qa.py --a REF.exe --b CAND.exe --net NET.bnn [--only equality,options,perft,proto] [--depth 8] [--timeout 60]
```
Prints a PASS/FAIL table, exit code 0 only if all PASS.
- equality: 23 FENs (tactical, endgame, check, mate-in-1, perft positions), fixed depth 8, Threads 1, Hash 16, compares bestmove, last score, last node count of A vs B. Waits for `bestmove` before `quit`.
- options: every option from `uci` of B at min/max/default (check: false/true, combo: all vars; Hash capped at 256 MB, Threads fixed 1, EvalFile/Ponder/OwnBook skipped), fresh engine per value, depth 6 on 5 FENs, legal bestmove via python-chess. Bad value/hang => per-wait deadline, process kill.
- perft: uses the UCI `perft N` command (`info string perft N <count>`); startpos d5, kiwipete d4, pos3 d5, pos4 d4, pos5 d4 against the standard reference counts.
- proto: uci/isready/ucinewgame/position startpos moves/go nodes (legal, budget)/go+stop/go infinite (must not end alone)+stop/movetime/wtime/unknown command/quit.
Measured (same exe as A and B, Elo runs active): all four sections PASS, total ~15 s (equality 23/23, 58 options, 122 option/value runs).

## Finding: tests/test_default_off_options.py sent `quit` too early (verified)
The old `run()` piped all commands plus `quit` in one `subprocess.run(input=...)`. In `src/uci.cpp` `quit` (and EOF) calls `stop_search()`, which aborts the running search. Reproduced: `go nodes 30000` followed by `quit` prints no `info depth` line at all and only a fallback `bestmove b1c3`. The default-equality and smoke checks therefore compared fallback moves of aborted searches (score/nodes were `None`). Fixed in place: the test now keeps stdin open, reads until `bestmove`, then sends `quit`, has a 60 s kill timer, and raises if no `info` line preceded `bestmove`. After the fix it passes (10/10 default equality, same exe vs same exe, 5000 nodes).

## Finding: Windows `bench` crash (depth >= 5 with net, >= 6 without) - STACK_OVERFLOW
Reproduced with the standard build: `bt.exe bench 6` and `bench 5 NET` exit with `0xC00000FD` (STACK_OVERFLOW, shown as 127 by some shells) and print nothing, because the output is buffered; `bench 5` without net works, `bench 3/4` work. Also crashes via UCI `bench`.
Cause: `bench()` (src/uci.cpp, end of file) declares `Search s;` as an automatic object inside the FEN loop. `sizeof(bt::Search)` = 487,976 bytes (killers, history, corrections, root_move_nodes_ 32 KB, lmr tables ...). The exe has the default PE stack reserve of 1 MB (`SizeOfStackReserve 0x100000`), so the main thread has ~0.5 MB left for the recursive search; deeper searches overflow. Normal UCI searches run inside `Uci::search_` (a member, heap/Uci object) so they are unaffected; helpers are `make_unique<Search>`.
Minimal fix: `docs/V0.5/patches/bench-stack.patch` (NOT applied to src/): allocate the Search with `std::make_unique<Search>()` in `bench()`. Verified in a scratch build: `bench 6 NET` and `bench 8 NET` exit 0. It does not change search behaviour (only bench). Alternative: link with `-Wl,--stack,8388608`, which also protects other stack-heavy paths but changes the build.

## tools/n6_profile.py - NPS and feature table
```
python tools/n6_profile.py --exe E.exe --net NET.bnn [--mode nps|features|both] [--depth 9] [--reps 3] [--features auto|A=1,B=1]
```
- nps: 12 FENs, fixed depth, Threads 1, Hash 16, `ucinewgame` before each search, median of reps; per-FEN nodes/ms/nps and total NPS.
- features: baseline vs each `Option=value` (auto = default list of search feature switches; options missing in the exe are skipped), summed nodes/ms with delta% vs baseline.
Sample (build of this branch, h512-a10w.bnn, depth 9; NOISY, machine busy with Elo runs): total NPS about 1.43-1.53 M, baseline 464,591 nodes. Node deltas are deterministic, time/NPS deltas are not. Examples: LMP=1 -59% nodes, IIR=1 -24%, LmrAdapt=1 -21%, RFPImp=1 -21%, Singular=1 +31%. Re-run on an idle machine (reps 5+) before any NPS conclusion.
Keep runs short while Elo measurements run; the sample takes about 1 s (nps) and about 15 s (features, reps 1).
