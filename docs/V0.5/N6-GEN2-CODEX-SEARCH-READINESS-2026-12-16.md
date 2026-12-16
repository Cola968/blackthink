# N6 Gen2 Codex search readiness — 2026-12-16

## Scope and current evidence

Branch: `codex/n6-gen2-search-optimization-20261216`, based on RC1 source `ce2c46a22b145a1c72c045e2d48e13d146b188cf`.

The Gen2 result report identifies H512-C4 as the current measured net champion: against H512-25M, its 3+0.03 run reached the predeclared 100-pair decision point at +65.0 Elo [ +33.3, +97.9 ], LLR +5.14, H1 accepted; 108 pairs finished at +63.4 [ +32.8, +95.1 ]. C4 also beat C3 by +13.1 [ +2.8, +23.4 ] over 2,340 fixed-node games. These are Claude's results, not an independent Codex confirmation. The report explicitly leaves external calibration and independent confirmation open: [Gen2 report](https://github.com/Cola968/blackthink/blob/claude/n6-nnue-repair/docs/V0.5/N6-GEN2-RESULTS-2026-12-16.md).

Local evidence at 19:59 MEZ: `chainG22.log` is on `train h512-c5`; the last checkpoint showed epoch 9/12 at 19:57:35, and GPU utilization was 89%. I requested an exclusive Codex slot on [issue #48](https://github.com/Cola968/blackthink/issues/48#issuecomment-7782178675). No test, build, match or SPSA run has started. The local preview handoff JSON is from Dec 13 and does not constitute a current CPU release. The CIM command-line query is access denied; unknown Python processes were left untouched.

## Frozen engine/net identity

Verified locally with SHA-256:
- RC1 executable used by Gen2 matches the package manifest: `d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58`.
- H512-25M baseline net: `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`.
- H512-C4: `94824f5d7e8322acb3deed78493249f14282961e67a72bb67243c117df7796a7`.
- H512-C3 (the immediate parent): `6acec3792f50068f563dc39af9f601d93a0c96aa57a616d24c2a1ba3c12f083d`.

Package source: `ce2c46a22b145a1c72c045e2d48e13d146b188cf`; build: llvm-mingw clang++ 23, C++20, `-O3 -DNDEBUG -march=znver3 -mavx2 -flto -static -pthread`, 32 MiB stack, PGO from `bench 9 <net>`. This exact RC1 binary and H512-25M net were used for the C4-vs-A report. Hashes were independently recomputed from the local files; no binary/net was modified.

## Search source comparison (source inspection only)

At the pinned Blackthink RC1 source, current defaults are:
- active: history gravity; integer LMR (`LMRBase=75`, `LMRDiv=225`); RFP (`RFPMargin=80`, depth 6); quiet futility (`FutMargin=110`); SEE pruning (`SeeQ=60`, `SeeC=100`);
- default off: continuation history, LMR-history adjustment, correction history, fractional LMR, NodeTM and TM07. Existing support is present; these are not missing features.

The inspected Fable 5.2 design uses capture-history/SEE good-bad staging, threat-indexed quiet history, continuation history at 1/2/4 ply, pawn-structure history, history-aware LMR, and root-node-share / move-stability / score-drop time allocation. Its README reports joint SPSA tuning, not transferable parameter values. Opus 5.5 describes log-log LMR adjusted by PV/cut/improving/history/killer signals; it reports rejecting several correction-history and performance variants and notes that its H512 was slower and weaker than its H256. Sonnet 5.5 describes 1/2/4-ply history, correction history and fixed-node screening followed by time-control testing. These are implementation/process references, not Blackthink evidence:
- [Fable 5.2 README](https://github.com/stevemaughan/fable-5.2-chess-24hrs)
- [Opus 5.5 README](https://github.com/stevemaughan/opus-5.5-chess-24hrs)
- [Sonnet 5.5 repository](https://github.com/stevemaughan/sonnet-5.5-chess-24hrs)

The local Blackthink code already exposes most analogous mechanisms. The work should tune existing options on frozen C4 (or whichever net Claude qualifies next), rather than port code or assume the other engines' winners transfer.

## Experiment preparation committed

Added `tools/n6_search_spsa.py` and `tests/test_n6_search_spsa.py` in commit `08c9091` and `c9279a7` on this branch.

The SPSA screen:
- pins engine, net, runner and opening hashes in a resume manifest;
- uses the existing paired-opening `tools/sprt.py` runner, 1 thread and equal Hash/Move Overhead;
- defaults to 10k nodes, 4 concurrent one-thread games and 16 opening pairs per iteration;
- tunes continuous `LMRBase`, `LMRDiv`, `RFPMargin`, `FutMargin`, `SeeQ`, `SeeC` and `AspDelta`;
- is explicitly only a noisy screen. It does not choose a champion; any finalist needs a new, frozen independent SPRT.

Feature toggles remain separate paired tests: `ContHist` only with its required `HistGravity` learning; `CorrHist` independently; `LmrHist` with `HistGravity`; `NodeTM` and `TM07` only at real UCI clock controls. No parameter or feature test was started. The existing `tools/search_queue.py` was extended in commit `a3dbfb7`: it adds paired `NodeTM`/`TM07` candidates, rejects these clock-only switches in fixed-node mode, explicitly pins 1 thread / 128 MB / Move Overhead 0 / Ponder false, and logs engine/net/opening hashes. History dependencies are unit-tested. A no-engine dry-run verified that NodeTM uses `3+0.03` and that the node-mode guard rejects it. The combined local unit suite is 5/5 passing (`tests/test_n6_search_spsa.py`, `tests/test_search_queue.py`, commit `946e4ab` added the queue tests).

Validation completed without engine load:
- Python 3.15 `py_compile`: pass.
- SPSA unit tests: 3/3 pass.
- `--dry-run` against the pinned RC1 executable, local H512-C4 net, balanced openings and existing SPRT runner generated the expected paired command; no engine process launched.

## Search candidate prepared: four-ply continuation history

Fable and Sonnet both document continuation-history contexts at 1/2/4 plies. Blackthink RC1 already allocates three context tables and has the third context implemented, but `SearchParams::cont4` was compile-time constant 0. I changed this on the experiment branch to a default-off runtime `ContHist4=0` option, used by the existing third-context score/update loops. The candidate queue entry is cumulative: `HistGravity=1, ContHist=1, ContHist4=1`; the unchanged two-context arm remains `Cont`. The branch tests ensure the dependency is represented.

This is only a technically prepared experiment, not evidence of a strength gain. No C++ build or engine search has run yet. The default-off path must be checked against the exact RC1 bench/search signature, UCI option enumeration, and CTest after CPU release; then run the paired fixed-node screen and separate time-SPRT, recording NPS cost.

## External calibration preparation (not an Elo result)

The C4 SPRT log used `balanced_8ply.txt`, SHA-256 `af027ff37a4efdeab2645cd7426efaf026d4f2b870fe28b83d9b0454a55cb59a` (400 openings). The local `balanced_8ply_confirm.txt` has SHA-256 `fce7cfa7d44c71b28a00b2458cb55ae27310b324aff7daeb96614541c27d62cf` (400 openings) and shares only 1 exact move-line with that C4 set. Use the confirm file for a fresh confirmation set; screen for transpositions before treating it as fully independent.

The current CCRL list snapshot places Stash 36.0 64-bit single-thread at 3336, with a separate 4CPU entry at 3395; Laser 1.7 appears as 3337 with 4CPU. The primary 1T anchor should therefore be the one-thread Stash 36.0 package, with version and binary SHA checked before use. Four-thread entries are not interchangeable with 1T calibration. The official list changes over time: [CCRL current rating list](https://computerchess.org.uk/4040/rating_list_all.html). The CCRL 24-hour benchmark results (10+0.1) are a different proxy scale; do not label them official CCRL ratings. A formal submission requires a separately frozen package and the CCRL's then-current testing process.

## Next actions after Claude's slot response

1. Confirm which net is the current champion after C5 completes and obtain its exported file/hash and an explicit CPU window.
2. Run an independent, fresh-opening C4-vs-H512-25M screen and predeclared time-SPRT, reusing no C4 games from Claude's logs. Record W/D/L, paired SPRT state, forfeits, options, executable/net/opening hashes and hardware condition.
3. If strength is independently supported, test discrete search options one at a time with the existing paired SPRT harness; start with clock-dependent NodeTM/TM07 and history dependencies. No concurrent jobs.
4. Only then run the continuous SPSA screen; freeze the best vector and verify it on a separate opening set and real time control.
5. Calibrate externally against version/hash-pinned CCRL anchors with paired openings. No official rating claim until sufficient games are complete.

No engine search code, NNUE, production binary, main branch or live configuration has been changed.
