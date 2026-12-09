# N4 fast generator: port existing Blackthink fast legal path (2026-12-09)

## Scope and evidence
The production configuration records source f2ac4c071718cf65f2e0eecb531b11c3fb6c11de.
Its src/position.cpp, src/movegen.cpp and src/search.cpp Git blob SHAs match those
on the directional SEE experiment e784cb1d99ffefd818c4220ca25c55d6f5365969.
They still use mailbox attack scans, full make/unmake at legal-move generation,
and full legal lists before horizon TT/stand-pat cutoffs. The existing independent
Blackthink V14 legal-path work was not in that N4 source. This branch ports those
own implementations, not external engine code, and retains directional SEE V2.
The active Windows generator, its binary identity, raw data, live bot, main and
Claude's branches remain untouched.

Changes: reverse leaper and sliding ray masks, pin-based fast legal filtering
with full make/unmake for exceptions, ordered own-occupancy iteration, early
legal-move existence test, and deferred capture/promotion-only qsearch list.
Mate, stalemate, en passant, and 50-move precedence are unchanged. Candidate
and reference have identical move ordering and fixed-depth benchmark output
apart from timing.

## Measured results
Xeon Platinum 8573C, GCC 14.2, C++20 -O3 -march=x86-64-v3 -DNDEBUG, 1 CPU
affinity, N3 network SHA256 ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e.
The direct speed comparison uses the directional SEE V2 build as the reference
(both binaries include it). Six interleaved repetitions each:
- Depth 8: 348,612.5 -> 1,899,370.5 NPS, 5.448x, 445,544 identical nodes.
- Depth 9: 363,420.5 -> 1,995,807.5 NPS, 5.492x, 763,364 identical nodes.
- Native self-play, identical 8 opening lines, 4000/400 nodes, 16 MB TT,
  8 opening plies, sample every 3, 300 ply limit; three interleaved runs:
  median 2.86229 -> 0.56026 seconds, 5.109x. Each run has identical 918 plies,
  288 samples and non-timing statistics.
- Additional native differential from the ORIGINAL pre-SEE frozen source
  c3faecf: 64 distinct seeded legal openings, 7,984 plies, 2,513 samples,
  all moves, scores, samples, terminations and non-timing stats identical.
- 5,935,744 attack queries, 1,346,767 legal moves with exact reference digest
  1ac10c5911ee787a.
- 125,184 positions / 3,669,315 legal moves / 466,582 tactical moves: tactical
  order equals filtered full legal list; key/FEN preserved; digest 462090131095bdf1.
- Perft suite passed (startpos depth 5, Kiwipete depth 4, EP/pins, promotions
  and remaining reference positions). Search, UCI, NNUE A1 and A2 tests passed,
  48 search accumulator tests zero mismatches; classical bench 5 remains 55472.
- Independent python-chess SEE reference: 632 captures / 400 positions,
  zero mismatches.

This is a substantial speed candidate, NOT a measured 5700X or 8-worker result,
NOT an Elo claim, and NOT an authorization to replace the frozen campaign.
The smaller test workload and host contention can affect the speed ratio.
Raw timing reports are in this directory.

## Adoption
1. Freeze a Windows build, record hashes, use exactly the production teacher
   and node policy. Run CTest and extended native parity with original builds.
2. Run isolated 8-worker tests at identical config on disjoint test roots
   (no concurrent generator or bot load affecting measurements). Measure
   accepted unique positions/hour including pack/QC, not only NPS.
3. If equal-label parity and speed persist, finish the active chunk safely;
   never change its identity. Continue in a separately named campaign with
   a nonoverlapping opening/seed domain, new source/native binary manifest,
   and independently verified raw data. Deduplicate and QC across campaigns
   at mix/export time. Retain all previous part files.
4. Keep current 5M and full quality gates. GPU pilots can use smaller
   independently quality-checked snapshots. No external weights/labels.
   Timed match approval is needed before changing Lichess engine.

## Reproduction
Use the original repo and this branch in separate worktrees, identical
compiler options. Build engines blackthink and bt_selfplay, then:
```sh
python tools/benchmark_see_directional.py OLD/blackthink NEW/blackthink /path/N3.bnn 8
python tools/benchmark_see_directional.py OLD/blackthink NEW/blackthink /path/N3.bnn 9
python tools/benchmark_native_hotpath.py OLD/bt_selfplay NEW/bt_selfplay /path/N3.bnn
```
For differential attack/move generator tests build tests/test_hotpath_digest.cpp
with each worktree's src/position.cpp and src/movegen.cpp, compare exact stdout.
Build tests/test_hotpath_tactical.cpp with the new source. Reproduce the 64
opening test with tools/check_native_hotpath_64.py (uses included fixed opening
list in docs/V0.5/N4-HOTPATH-OPENINGS64.txt, passed as fourth argument). The native speed pilot used e784cb1
as OLD; the 64-opening test used c3faecf as OLD.

## Other opportunities from source audit and external research
- Search still builds complete lists before main-search TT/RFP. A staged
  TT-first picker with legal terminal guard is a high-priority independent
  pilot. Do not copy external source. Preserve checkmate/stalemate semantics,
  then test deterministic parity or paired strength if order changes.
- A2 evaluation currently builds a 12-bitboard post-move snapshot even when
  no king-bucket refresh occurs; compute it only on a bucket crossing.
- Compare 2k/3k/4k node budgets under equal wall time, endgame curriculum,
  and early adjudication as distinct data recipes. Validate labels and Elo
  rather than assuming raw position throughput is learning throughput.
- Seven 40-epoch arms and two serial SPRTs per arm per milestone make early
  iteration costly. Prioritize a verified warmstart and independently screen
  candidates with fewer epochs; preserve full acceptance gates and compare
  finalists directly by games rather than ranking architectures by loss.
- The 25M milestone training path referenced a non-existent subdirectory
  despite reusing the root pack. Fixed on codex/n4-milestone-safety with unit
  test and manifest identity check; no active configuration changed.
- Future: threat-indexed quiet/capture history, measured depth/time manager,
  sparse trainer throughput, per-phase teacher error mining; avoid overlap
  with Claude's Capture History, ProbCut, Singular, ARM and SPSA queue.

References (methods only; no code, labels or networks imported):
- https://www.cs.vu.nl/~wanf/theses/bijl-tiet-bscthesis.pdf (staged move generation)
- https://official-stockfish.github.io/docs/nnue-pytorch-wiki/docs/nnue.html (incremental and lazy accumulators)
- https://github.com/TomGreenwoodPhysics/sgurr-chess-engine (self-play training, validation-loss pitfalls, seed noise)
- https://arxiv.org/html/2412.17948 (quiet-position dataset study, Xiangqi; verify applicability)
- https://chessprogramming.org/Sequential_Probability_Ratio_Test (strength testing)
