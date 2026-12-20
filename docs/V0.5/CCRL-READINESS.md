# CCRL readiness — Blackthink 0.6.0 (provisional label) — state 2026-12-19 ~22:55
**Overall: NOT READY / BLOCKED.** Nothing published, sent or contacted. No CCRL Elo is claimed.
Candidate (pre-rename, **to be superseded by the 0.6.0-named build**): `gen2-run/release-test/pkg-a11w/` — exe `af5fc64c1bc429e48ba3198ec813bfa2ec00a8af1e6291ea941dd65210c3dbb6` (source `claude/n6-v06-rc2-ttfix` 7b4b47f), net A11W `dbf0e5be384abd5a3a49522081229fffb179568844c9ac6e702e9939fe512734`, defaults incl. `Singular=1`. Staging folder `gen2-run/release-staging/blackthink-0.6.0/` (built by `tools/n6_package_ccrl.py --stage`, verified PASS; zip locked until `OWNER_APPROVAL.txt` exists).

## 1. Status table
| # | Check | Status | Evidence / reason |
|---|---|---|---|
| **Technical** | | | |
| T1 | File identity (exe, net hash; net = A11W champion) | PASS | `release-test/prematch-check.json` 2026-12-19 22:00 |
| T2 | Autoload == explicit EvalFile, not classical | PASS | 8 positions depth 9, 0 differences; classical differs in 7/8 |
| T3 | Warning when net missing / corrupt, silent when valid | PASS | prematch-check (RC2 fix) |
| T4 | Perft, UCI protocol sanity, 58 options | PASS | `prematch-qa.txt` OVERALL PASS |
| T5 | TT mate/halfmove patch (unit regression, impact) | PASS (unit) | `tests/test_tt_halfmove.cpp`; 20 searches identical nodes/score/bestmove vs RC2; **static, no game-level failure shown** |
| T6 | Codex review of TT patch 32cb04b..7b4b47f (+1 line rename) | RECEIVED (static), RUNTIME OPEN | Codex commit 6d1d115 (2026-12-20 11:50): static logic review of the mate-cutoff guard accepted (conservative, only extra searches possible, no wrong score); NO blocking defect named. Open gaps named by Codex: tests/test_tt_halfmove.cpp not registered in CMake/CTest, and no end-to-end test through the real Search::negamax TT-cutoff path. Runtime regression stays OPEN until Codex' window CODEX-N7-20261220-1200-SEARCH-REGRESSIONS has run and passed. |
| T7 | Reproducible build (bit-identical twice) | PASS | af5fc64c both builds |
| T8 | DLL dependencies | PASS (static) | imports only KERNEL32 + 12 `api-ms-win-crt-*` sets (13 DLL names); no vcruntime/libc++/winpthread DLL |
| T9 | Clean Windows system without dev environment | NOT TESTED | needs a clean machine/VM; UCRT present on Windows 10/11 only by assumption |
| T10 | CPU without AVX2 (scalar path) | NOT TESTED | code path exists (`evaluate_scalar`), never executed on such CPU; Intel CPUs also untested |
| T11 | Compatibility suite t2–t8 (Hash 128/256/512, Threads=1, ponder, openings, no learning, go/stop, ucinewgame, paths, cwd) | NOT TESTED | script ready: `tools/n6_ccrl_compat.py`; runs only in a lease window, not at night. t1 handshake PASS (defaults in `release-test/uci-handshake-af5fc64c.txt`) |
| T12 | Time controls: 120+1 and 40/900 with movestogo | NOT TESTED (code PASS by reading) | `search.cpp` 760-780: movestogo clamped to 40, soft `t/mtg+0.75inc`, hard `min(t-overhead, 3*soft, t/3+inc)`; test t8 prepared (scaled 1/100 and `--full`). `sprt.py --tc` supports only `base+inc` → a full 40/900 **game** test has no driver (not tested) |
| T13 | Regression (mate/draw/bullet) on this binary | NOT TESTED | scheduled after R0/R3 |
| T14 | Multi-thread test incl. helper-history invalidation after net/EvalMode change | NOT TESTED | scheduled after R0/R3; strength with Threads>1 never measured |
| T15 | NPS / time-to-depth | NOT TESTED | diagnostic only, no threshold (owner) |
| T16 | `id name` string | **BUILT + PASS (2026-12-20 09:38)** (was: DECIDED, build pending) | owner decided 2026-12-19 22:50: version name **Blackthink 0.6.0**. Source change only `src/uci.hpp` ENGINE_NAME (branch `claude/n6-v060-release`, 81a32c7, parent 7b4b47f). **The new binary gets a new hash; `af5fc64c…` is superseded as soon as the build exists** (build in a lease window tomorrow before R0/R3; two builds must be bit-identical). Binary-bound checks to repeat on the new hash: prematch (identity/autoload/warnings/perft/UCI/options), compat suite, R0, R3, regression, multi-thread, NPS. Carried over (search code identical, 1-line string change): T1 and net comparisons. |
| **Own quality goals** | | | |
| Q1 | R0 package vs frozen A8F, 200 pairs, lower CI > 0, 0 candidate time losses | NOT TESTED | approved criteria; scheduled 2026-12-20 09:00 after Codex review |
| Q2 | R3 package vs N5.1, 200 pairs, point ≥ 0, lower CI > −30, 0 time losses (non-inferiority, not a gain proof) | NOT TESTED | idem |
| Q3 | 504/515 blunder gate | NOT TESTED / owner decision open (E3) | existing project gate, not a CCRL requirement |
| Q4 | External calibration of this exact binary | NOT TESTED / owner decision open (E4) | not shown to be a CCRL requirement |
| **Documents / rights** | | | |
| L1 | README, INSTALL, CHANGELOG, SHA256SUMS (English) | PASS (drafts) | `release/0.6.0/`, staged; content to be re-checked after test results |
| L2 | Project licence, test licence, third-party notices | BLOCKED | `CCRL-LICENSE-REVIEW.md`: licence undecided; mingw-w64 licence texts missing; GPL tooling question open |
| L3 | Packaging script with allow-list and hash check | PASS | `tools/n6_package_ccrl.py` (`--stage --verify` PASS; `--zip` needs owner file) |
| **CCRL conditions (official pages read 2026-12-19: computerchess.org.uk/ccrl/4040/about.html and /404/about.html)** | | | |
| C1 | Own book off / engine can disable it | PASS | `OwnBook` default false, no book in engine |
| C2 | Ponder off | PASS | default false; engine searches only on `go` |
| C3 | Learning off | PASS (design) | no learning/persistence in engine; t5 file-check NOT TESTED |
| C4 | Hash 256/512 settable, tested with same value | PASS (option range 1–4096) | run test t2 NOT TESTED |
| C5 | Interface "any" (UCI) | PASS | |
| C6 | How an author asks for a test / author permission / minimum strength / licence / source requirement | NOT VERIFIED | not stated on the pages read; forum (kirill-kryukov.com discussion board) not read; no contact made |
| C7 | AVX2/64-bit build preference | NOT VERIFIED | not stated on pages read |
| C8 | Tablebase use (CCRL tests with 4–6-piece TBs) | NOT TESTED | engine has no TB support; effect on adjudication/rating unknown |

## 2. Internal comparisons (orientation for opponent selection; relative, local, NOT CCRL Elo, not additive across rows)
All 10+0.1, 1 thread, paired openings `balanced_8ply`, local hardware.
| Comparison | Result | Note |
|---|---|---|
| A11W vs A10W (same binary, both Singular=1), 300 pairs | +32.5 [+16.6, +48.6], 0 forfeits | T1, exclusive |
| A10W vs A8F (calibration binary), 150 pairs | +23.2 [+3.2, +43.3] | |
| Singular=1 vs 0 on A10W, 150 pairs | +36.0 [+15.5, +56.8] | |
| c0 (Gen12, provisional) vs A11W | fixed-node +37.9 [+15.0, +61.1] (H1); 3+0.03 +14.5 [−2.7, +31.7] inconclusive | c0 not part of the release |
| Night gauntlet (A10W+Singular, 2500 games): Stash 25 +326, Stash 30 +143 [+113,+176], **Stash 33 +26 [−4,+56]**, **Stash 37 −134 [−162,−106]**; Koivisto 8.0 −443, Sonnet 5.5 −149, Opus 5.5 −239, Fable 5.2 −338 | per-opponent score differences only | the Stash 30–37 range was the closest in strength then; A11W was not re-measured against them |
Suitable opponent range for future local checks: engines between Stash 30 and Stash 37; outside it the results are too lopsided. The mapping to any public rating list is **unknown**; no CCRL Elo is derived.

## 3. Open owner decisions
E1 release combination (as frozen), E3 504/515 as precondition, E4 calibration as precondition, E7 version string `0.4` vs `0.6.0` (changes binary), L1–L4 licence items, final approval for any release step (none given).


## Update 2026-12-20 09:42 — release candidate rebuilt as Blackthink 0.6.0
- Source commit `81a32c7644f8645c295ed02140101537baaea47a` (branch `claude/n6-v060-release`; diff to 7b4b47f = one line `ENGINE_NAME`). Toolchain/flags identical to the frozen build. Two builds bit-identical.
- **New exe SHA-256 `197abac0aa24a06c533e0bd2cbaf4c6dd0a08f6129b496b570978d4555b1f197`** (supersedes `af5fc64c1bc429e48ba3198ec813bfa2ec00a8af1e6291ea941dd65210c3dbb6`, kept in `release-test/pkg-a11w-superseded-af5fc64c/`). Net unchanged: A11W `dbf0e5be384abd5a3a49522081229fffb179568844c9ac6e702e9939fe512734`.
- Equality to previous binary: `bench 10` with A11W: 9 output lines, all but timing identical (1,047,834 nodes); 20 positions depth 11 (Threads 1, Hash 64, explicit EvalFile): 0 differences in bestmove/score/nodes. `id name Blackthink 0.6.0` confirmed.
- Full prematch rerun on the new binary: all_ok = true (identity, autoload==EvalFile, autoload!=classical, missing/corrupt warnings, perft/UCI/options QA).
- Staging folder rebuilt and verified (consistency PASS: version strings, hashes, placeholders; VERIFY PASS).
- Frozen release candidate = exe 197abac0… + A11W + package defaults incl. Singular=1. **R0/R3 and all binary-bound tests (compat suite, regression, multi-thread, NPS) run on this hash only.** Not yet started: R0/R3 blocked by missing Codex TT review (T6); previous internal evidence (T1) was measured with the predecessor binary (identical search/net, differs only in the id string).


## Update 2026-12-20 12:45 (owner orders)
- Preferred net for 0.6.0: **Gen13 c0** (`134fc41c…`, exe 197abac0 unchanged); **A11W stays the fallback**. Package `release-test/pkg-gen13c0` prematch PASS (`docs/V0.5/prematch-gen13c0.json`).
- R0/R3 run on this package without the written review (owner waiver 2026-12-20); criteria unchanged. Final release approval, Codex runtime regression and licence review stay open.
- Gen14 is developed independent of the release; no postponement of 0.6.0 for a new generation.
