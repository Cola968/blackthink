# N6 opt-in in-tree Syzygy WDL candidate

Independent Linux branch from the exact Claude RC commit `1b665bf05f8c52f27bd58d92c457ddda4d253460`. This branch is not merged, released, or enabled on the owner's machine. The H512 network is unchanged (SHA256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`).

## What was implemented

Optional Fathom WDL probing both in main search and quiescence, before ordinary TT and selective pruning, only in eligible non-root positions with halfmove clock zero, no castling rights, supported material and no counterfactual null-move subtree. Existing terminal checks remain first. Failed probes fall back to ordinary search. Exact WDL maps to a synthetic win/draw/loss result (+20000/0/-20000), NOT mate distance or literal centipawn evaluation. Cursed win/blessed loss maps to draw. Synthetic decisive tablebase scores are not stored directly in ordinary TT entries. No public API calls during live search. UCI SyzygyPath is opt-in. Builds without Fathom compile out the hot-path probe guard and do not advertise SyzygyPath.

The older root DTZ implementation is separate; this candidate does not provide complete root DTZ move selection. Never use as a complete tablebase-aware release without further validation, including rule50/repetition, mate preference, SMP, root decisions and cold-file I/O.

## Reproduce

Fathom tested at [c9c6fef0dddc05d2e242c183acf5833149ab676d](https://github.com/jdart1/Fathom/tree/c9c6fef0dddc05d2e242c183acf5833149ab676d) (MIT license). Provide this source root locally; do not download all seven-piece tables. Only trusted, hash-verified table files should be used; upstream Fathom can terminate on serious file/mmap failures. No guarantee for corrupt files.

```sh
cmake -S . -B build-wdl -DCMAKE_BUILD_TYPE=Release -DBT_FATHOM_DIR=/path/to/Fathom
cmake --build build-wdl --config Release
python tests/test_wdl_oracle.py build-wdl/test_n6_wdl_probe /path/to/tables
python tests/test_n6_wdl_integration.py build-wdl/blackthink /path/to/tables /path/to/h512-scratch-25m.bnn
```

The test files came from [python-chess data/syzygy/regular](https://github.com/niklasf/python-chess/tree/master/data/syzygy/regular): KQvK, KRvK, KPvK, KBvK, KNvK, KQvKR, KPPvK, KRPvK, KQvKP, KNPvK, KBPvK WDL. The oracle compared Fathom to python-chess 1.11.2. A test set dependent on these exact material files is not expected to pass unchanged with a random subset. No seven-piece material files were downloaded.

Manual Linux x86-64-v3 build with G++ C++20 and GCC Fathom C11, -O3, -DNDEBUG, one thread for the search tests. Fathom-enabled final binary SHA256 `79e7d6a0246a39b583dbe3a6d625316d45edfba9fde49244eeb7fa3594d857c8`, identical to the initially tested binary after the disabled-build compile-guard edit.

### Verified

- 900 independently scored legal nonterminal three- and four-piece positions, across nine material classes, with zero WDL disagreement; 2 additionally rejected unsupported / nonzero-clock inputs (902 total). KBvK and KNvK were intentionally excluded from the nonterminal sample by python-chess's game-over test.
- 60 legal captures from larger positions into covered nonterminal endings, 20 per WDL outcome; 120/120 searches (depth 1 and 3) correctly returned the outcome with a legal forced move and no false mate. Repeated with the standalone repository integration script and exact H512.
- Missing directory and empty path disabled the probing successfully.
- Disabled tablebase parity vs exact unmodified correctness RC: 504/504 matching best move, score, completed depth, seldepth, node count and PV on the existing development suite at 25k nodes (timing/NPS excluded). No holdout opened.

Original nine-piece short-097 start and seven-piece loss child are documented in the independent verification branch. The exact seven-piece child was independently adjudicated via Lichess; it has **not** been reproduced with this local Fathom binary because the corresponding table files and promotion/capture dependencies are not installed. This is a demonstrated implementation of the missing mechanism, not a proof of repairing the entire original game or a certified strength gain.

### Required before publication

Windows/PGO build; independent correctness suite, SMP stress and clock (bullet and longer) gates, exact original seven-piece regression if selective table files are installed, root DTZ integration as an independent candidate, 504 plus untouched holdout and real matches with identical time budgets. Do not enable tablebase by default or download large databases on C:. Coordinate CPU access with Claude/Codex. Existing main, network, Lichess and release gates unchanged.
