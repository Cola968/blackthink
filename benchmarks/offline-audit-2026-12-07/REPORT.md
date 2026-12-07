# Blackthink offline QA report — 2026-12-07

## Scope and evidence status

The attached offline package was extracted to `work/blackthink-offline-2026-12-07/Blackthink-Offline`, separate from the existing repository. The archive SHA-256 is `0089FA9A061F766D86416A571EDDA67819629E3D30B1514B05C8367788717EB8`.

`verify.py` passed for all five manifest snapshots (V0.2, V0.3, V0.4, Evolution and Studio), including every listed file blob and reconstructed Git tree hash. The snapshot SHAs below are **manifest claims whose files and trees were verified**; the ZIP is not a Git bundle, so these are not independently resolved Git commit objects or refs:

| Snapshot | Manifest SHA | Tree SHA | Files |
|---|---|---|---:|
| V0.2 | `e03650126bf68c7e7b45c2c18c9c4677a6a9f985` | `a0b75f013a84f8579cc92ba3d82fd0cd78d35b06` | 36 |
| V0.3 | `de7ba5d6d255bc6fd4e5a16688c2a710a2e8af0a` | `d686e25d8b294cf8408d868c34c349656f439d21` | 129 |
| V0.4 | `0d8990ebce33da0d18f8e853cdc20ed7c5e7982c` | `885c13e4748bbb6146a1fb7b1b88e8944524b6e1` | 124 |
| Evolution | `9c4abdcfb102c4e6857f1decad9d441c6d7a7d41` | `fc6804d2ac9a6c33f8222b5c85120f2cbe082af6` | 113 |
| Studio | `a874003c2dcc8c9ce0399ea4c3f6cb0717b001cc` | `1739842f31af850c5d3081ec525820af82a3e687` | 106 |

No remote was contacted and no Git refs, source snapshots or upstream histories were fabricated. The existing `main` and Claude development branches were not changed.

## Builds and regression tests

Machine identity was read locally as **AMD Ryzen 7 5700X, 8 cores / 16 threads**. Toolchain: Clang 23.1.7, CMake 4.1.3, Ninja and Python 3.12.16; `python-chess` 1.11.2. All five C++ targets were configured `Release` with `-mavx2` and built from their separate archived source trees. The executables ran on this host. Build directories are beside the extracted snapshots.

| Target | Build | CTest | Additional checks |
|---|---|---|---|
| V0.2 | Pass | 3/3 pass | UCI handshake; bench 5 |
| V0.3 | Pass | 3/3 pass | UCI handshake; bench 5 |
| V0.4 | Pass | 3/3 pass | UCI handshake; SEE differential: 632 captures / 400 generated positions, 0 mismatches |
| Evolution | Pass | 3/3 pass | Python unit tests 8/8; smoke plan and 4-game smoke campaign pass |
| Studio | Pass | 3/3 pass | Python unit tests 4/4; CLI help and source review pass |

The V0.4 CMake file registers the SEE test with the literal command `python3`; no `python3` launcher is on this Windows PATH. I therefore ran the same `tests/test_see.py` directly with the existing Python 3.12 environment. The differential test passed; the CMake test declaration itself is not Windows-portable as written. Sanitizers were not run on this Windows build, so this report does not claim Windows ASan/UBSan/TSan coverage.

An independent deterministic harness compares exact legal root moves and depth-2 per-move divides against `python-chess` on 35 legal positions per version (32 random positions, seed `20261207`, plus five castling/en-passant/promotion edge positions): **all three versions matched exactly**. The pre-existing perft test suites also pass their start-position, Kiwipete, en-passant/pin and promotion references, and verify make/unmake/FEN round trips. Harness: [audit_random_perft.py](../audit_random_perft.py).

### Binary hashes and local search-speed sample

| Version | Executable SHA-256 | `bench 5` nodes | Time | NPS |
|---|---|---:|---:|---:|
| V0.2 | `9287DB8D1949621E3742DE0D28AB50CD9D2F195F76C395711FE87A8B7F4FF76D` | 1,548,873 | 2,640 ms | 586,694 |
| V0.3 | `107BFFD7779DFE024185E52A255EA56DA5391BB2CA75C82EA05748E88F069428` | 182,023 | 407 ms | 447,230 |
| V0.4 | `F3E45B1B3E7FDD8C18F557AC0DB11E8704988AF7C1C0AEFAE631474F99DF0409` | 54,476 | 136 ms | 400,558 |

These are one-run smoke benchmarks, not a statistically controlled speed comparison. Search node counts differ between versions and do not imply relative playing strength.

## Independent audit of the archived V0.3 campaign

I parsed the A/B PGNs independently with `python-chess`, checked move legality and mirrored opening sequences, cross-checked finished pairs against state records, then reimplemented the reported pair-score Elo, normal-approximation 95% interval and harness LLR. All **12 A/B runs** matched their reported W/D/L, pentanomial bins, score estimates and LLR within rounding. The independent audit utility is [audit_v03_sprt.py](../audit_v03_sprt.py); its complete output is saved below.

| Marginal run | Games, W/D/L | Relative Elo, 95% CI | SPRT replay / qualification |
|---|---|---|---|
| s1 vs V0.2 | 800, 248/304/248 | -0.0 [-14.6, +14.6] | Inconclusive after 400 pairs |
| s2 vs s1 | 182, 73/68/41 | +61.7 [+25.9, +98.9] | H1 at pair 89 |
| s3 vs s2 | 422, 158/149/115 | +35.5 [+9.2, +62.3] | Crossed H1 at pair 209; final LLR +2.83 fell back inside bounds, so end-of-run verdict says inconclusive |
| s4 vs s3 | 800, 295/216/289 | +2.6 [-15.4, +20.6] | Inconclusive; no gain demonstrated |
| s5 vs s4 | 464, 199/121/144 | +41.4 [+13.3, +70.0] | H1 at pair 230 |
| s6 vs s5 | 82, 39/31/12 | +118.8 [+63.1, +181.2] | H1 at pair 39; early-stop estimate is selection-biased and should not be read as a stable effect size |

The fixed-size cumulative A-series s6-vs-V0.2 comparison reports +202.6 Elo [ +158.8, +253.2 ] over 200 games; that is relative to V0.2 under the campaign's shared 3+0.03-second cloud conditions, not an absolute rating. In the marginal series, s1 and s4 remain unresolved/neutral rather than proven improvements. These values are **relative Blackthink results**, not CCRL-calibrated or official ratings.

**B4 data limitation:** its state file contains 400 internally consistent pair records and reproduces W/D/L and the final LLR, while its PGN has only 762/800 games (38 games missing across six incomplete pairs). The missing games cannot be replayed for legality from the PGN; their scores are supported only by the state file. No duplicate state indices were found. Across all games that are present in PGNs, the independent parser found no illegal-move or PGN errors, and all logged forfeits are zero.

The campaign's reported intervals use a pentanomial normal approximation, and the same finite opening set is reused in paired/color-reversed matches. The supplied interval calculation does not resample opening clusters/transpositions. Its uncertainty should be read with those limitations. The SPRT result checks reproduce the included harness's approximation; they are not an independent experiment on fresh openings.

## Evolution and Studio

Evolution's tests cover candidate-plan gates, incomplete/forfeit rejection and the exact LMR proposal edit. Its controller hashes/freeze-copies binaries and suites and the smoke run retained the same baseline hash with `release_approved: false`. On Windows I independently ran its dry-run and then four legal games across a one-pair screen and one-pair confirmation; both were labelled smoke-only, yielded no Elo, and had zero forfeits. The first attempt lacked the local compiler DLL path; the rerun with the already-installed toolchain path passed. The controller explicitly executes commands in a trusted plan with the operator's privileges and is **not a command sandbox**; review every plan before `--execute`.

Studio's unit tests cover live search score conversion, state snapshots, completed-match parsing and partial/non-finite training log rows. Source review confirms its HTTP server binds to `127.0.0.1`, exposes only the dashboard and read-only state API, and does not accept browser commands. I did not start a persistent dashboard server or an exhibition game. Its Python regression suite passed.

## CCRL calibration readiness

The packaged `gauntlet.py` and `calibrate.py` are available, and a calibration smoke run completed: one shared opening pair, both colours, each Blackthink build vs the locally available Stockfish 19, one thread, 128 MB hash, 0.2+0.01 seconds, concurrency 1. All six PGNs parse legally, each engine pair has color-reversed games, and there were zero forfeits. This was a **runner integration smoke only**, not a strength measurement. The calibrator correctly refused to output Elo with one unverified opponent and two games/version.

The available Stockfish binary identifies itself as **Stockfish 19**; SHA-256 `45BC8E4969147DB9C2EB533810637994619BFF0EACC81CCFD9854394901BCBD0`, with GPL-3 license file alongside it. It is not one of the user-supplied CCRL reference versions verified in the prior instructions. fastchess 1.8.3 is locally available (SHA-256 `A7AA6762058E1F699809E9F3D1A35B609E90DBB2C3DDE32D99099D641780EB9B`), but the package's Python gauntlet was used for calibration because it emits the JSONL format consumed by `calibrate.py`.

For the requested calibration, the runner accepts `--tc 120+1`, `--hash 128`, one concurrency slot, and per-opponent `Threads: 1`. `python-chess`'s engine API defaults `ponder=False`; setting the UCI `Ponder` option directly is rejected as automatically managed, so it must remain off through the runner's default play call rather than an `options` entry. Blackthink has a single search thread and defaults its Ponder option to false. Before any calibration Elo is emitted, acquire and verify exact reference binaries/licenses and matching dated CCRL Blitz ratings; prepare >=5 references and >=100 games per Blackthink version, with the same color-swapped opening pairs. Record the missing Blackthink tablebase support. The CCRL values supplied in conversation were not independently reachable or re-verified from this offline package. **No calibrated Elo is reported here.**

## Regression / release findings

1. **UCI identity mismatch, confirmed:** V0.2, V0.3 and V0.4 binaries all answer `id name Blackthink 0.2`. The V0.3/V0.4 snapshots are therefore misidentified to GUIs and match logs; correct the UCI version string in their development branches before release. No change was made to the verified offline snapshots in this audit.
2. **CTest Windows launcher issue:** V0.4's `see` CTest entry invokes `python3`, absent in the existing Windows toolchain PATH. The test itself passed when invoked through the existing Python environment; update CMake to discover and use the Python interpreter portably.
3. **V0.3 B4 PGN incompleteness:** 38 game scores have no move record. Keep the state file with the report; do not describe all B4 games as independently replayed or legality-checked.
4. **No Windows sanitizer result:** Release regression passed, but sanitizer coverage is not independently confirmed for these archived Windows builds.

These findings do not invalidate the perft/legality checks or the internal campaign arithmetic, but V0.3/V0.4 should not be released with the current UCI identity mismatch. Calibration remains prepared, not started as a rating exercise.

## Evidence files

- [All independent audit and CTest outputs](.)
- [V0.3 raw-data audit output](independent_sprt_audit.txt)
- [Calibration runner smoke PGN and JSONL](gauntlet-smoke/)
- [Evolution smoke run records](evolution-smoke/)
