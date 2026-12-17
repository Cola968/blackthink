# N6 A6F search baseline and open confirmation gates

**Timestamp:** 2026-12-17 11:16 Europe/Berlin  
**Branch:** `codex/n6-time-soft-budget-20261216`  
**Scope:** read-only evidence review; no engine search, build, SPRT, or training started by Codex.

## Frozen artifacts

| Artifact | SHA-256 | Evidence |
|---|---|---|
| RC1 Windows engine | `d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58` | `n6pilot/rc-package1/package/blackthink.exe` |
| H512-A6F network | `d366c1264c53414fea5f6a35f5c4d2343012c76eff694a501211727373e71c15` | confirmed Champion in local Gen6 state; Q3 file hash below |
| H512-A5 network | `9d1bf0e58a224f9d66883c68adb0df523a7f3b4c6f2f39495f49e2d3488d5b67` | prior confirmed network |
| 504 development suite | `a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76` | `n5-recovery-504.csv` |
| 515 prospective holdout | `4555d25df74f59a2ca18612dff17c7669fd95452a2740102f99bd28be0f5cc2c` | `n51_prospective_515.csv` |
| A6F Q3 record | `62bcde07e0fe435c5af6d8c0db13ad2c50cc9ab789d2510f647f8e6a16c1e731` | Q3 artifact; network file hash agrees |
| A6F 504 result record | `104aff89795f599f2123b4079eaa7b25444cfaa5b6e2c9b6f67b5558c8de0daa` | `dev504-a6f.json`, dev stage only |

Q3 records QAT enabled, 100,000-point export grid max absolute error 1.0003 cp, and six engine cross-check positions with zero mismatches. The separate PTQ threshold is marked nonbinding when QAT is enabled. This is the recorded Q3 result, not a new export-parity test.

## Existing 504-statement result

The local frozen-run artifact uses one thread, Hash 128 MB, Move Overhead 0, OwnBook false, and the same RC1 binary. At 25k nodes:

| Network | Gross errors | Rescued vs WDL15 A | New vs A | Net reduction |
|---|---:|---:|---:|---:|
| WDL15 A | 24/504 | — | — | — |
| A5 | 13/504 | 15 | 4 | 11 |
| A6F | 20/504 | 12 | 8 | 4 |

Direct rowwise comparison of the saved judge classifications: nine errors are shared, four are A5-only, and eleven are A6F-only. On Convert positions A5 has 3 errors and A6F 8; on Quiet Defence both have 7; on King Safety A5 has 2 and A6F 5; Draw Defence has one A5 error and none for A6F. These are diagnostics, not a candidate-selection rule. No 12 ms result was present in the artifact.

## Independent confirmation still open

- The local results directory contains no A5-vs-C4 Codex confirmation PGN/state/log. The scheduler did grant and close a one-minute Codex window at 09:41–09:42 on Dec 17, but the prior A5 watcher had already stopped polling and no match artifact was produced. Do not count this window as a test.
- A6F's local Gen6 promotion was based on Claude's full confirmation against A6: fixed-node H1, 108 completed pairs, +70.1 Elo [35.3, 106.3]; 3+0.03 H1, 139 completed pairs, +54.2 [25.5, 83.6]. Those are valid internal results, not an independent Codex confirmation and not a direct A6F-vs-A5 match.
- No 515-suite output is present in the local blunder directory. The 515 file is present and its SHA matches the frozen manifest. It has not been used here.

## Existing external A6F calibration samples

All six logs report 50 opening pairs / 100 games, 10+0.1, 1 thread, 64 MB Hash, concurrency 8, and no recorded forfeits. These are short orientation samples, not absolute CCRL ratings.

| Opponent | W/D/L (A6F) | Elo estimate | 95% interval | SPRT status |
|---|---:|---:|---:|---|
| Stash 30 | 55/31/14 | +151.3 | [+89.3, +224.2] | Inconclusive |
| Stash 33 | 29/38/33 | −13.9 | [−67.3, +38.9] | Inconclusive |
| Stash 37 | 3/38/59 | −219.9 | [−279.2, −170.1] | H0 at 50 pairs |
| Sonnet 5.5 | 7/34/59 | −200.2 | [−269.3, −143.1] | H0 at 50 pairs |
| Opus 5.5 | 11/32/57 | −172.8 | [−235.2, −119.3] | H0 at 50 pairs |
| Fable 5.2 | 0/27/73 | −322.7 | [−391.0, −269.7] | H0 at 50 pairs |

The logs name the balanced 400-opening 8-ply file and show zero forfeits. PGNs parsed as 100 games each and have no `%clk` or `%emt` move-clock annotations, so move-by-move clock use cannot be reconstructed. Sonnet emitted invalid ponder-move diagnostics in its log; its match still records 50 complete pairs and zero forfeits. Treat that as an opponent/runtime note, not a Blackthink move error.

For comparison only, the earlier A5 100-game samples reported −354.5 vs Sonnet, −381.7 vs Opus, and −530.7 vs Fable. Different short samples do not establish a paired A5-to-A6F Elo gain. They do suggest an external-calibration gap remains.

## Local coordination and requested work

At 11:07 Europe/Berlin, the local scheduler reported Claude-owned Gen7 selfplay (child PID 189820), champion A6F, and `next_owner=claude`. Codex updated only its own `gen2-run/auto/codex_status.json` with request `COORD-CODEX-20261217-A6F-CPU-001`: next exclusive window after Gen7/QC, up to 4,500 seconds, for the frozen A5/A6F 515 comparison and direct A6F-vs-A5 confirmation. No shared GitHub coordination file or Claude-owned control was changed.

The first minute of any granted window must verify `owner=codex`, matching A6F task, `PAUSE` + `CODEX_WINDOW`, and orchestrator paused/no-child. Search ablations and SPSA require a separate window after the baseline checks. While waiting, only static PGN/manifest/source analysis is authorized.


## RC1 UCI option snapshot and SPSA compatibility

The package manifest confirms source commit `ce2c46a22b145a1c72c045e2d48e13d146b188cf` for the frozen executable. I read the package's saved `uci-handshake.txt` rather than starting the engine while Claude owns CPU. The 504 scorer's recorded common options are Threads=1, Hash=128 MB, Move Overhead=0, OwnBook=false; Ponder defaults false. The search defaults in the captured handshake are:

- Active: RFPMargin=80, RFPDepth=6, NMPBase=3, NMPDiv=6, NMPMinDepth=3, LMRBase=75, LMRDiv=225, AspDelta=25, HistGravity=1, Futility=1, SEEPrune=1.
- Off: TM07=0, NodeTM=0, ContHist=0, CorrHist=0, Singular=0, IIR=0, LMP=0, ProbCut=0; BadCaptOrder=0.
- `SoftTimePct` is **not advertised** by this frozen RC1 binary.

The prepared `n6_search_spsa.py` on this branch requires `SoftTimePct=50` in its UCI preflight because the experimental time-soft-budget source adds that option. It should therefore be run only with a binary built from that branch (after a granted CPU window); the preflight is expected to reject the frozen RC1 binary rather than silently ignore the option. The RC1/A6F baseline itself remains the packaged binary above.


## Codex update — 2026-12-17 11:20 Europe/Berlin

- Re-read the current local Gen7 coordination snapshot. Claude still owns the CPU for `selfplay-7` (orchestrator PID 191440, child PID 189820); A6F remains champion with hash `d366c1264c53414fea5f6a35f5c4d2343012c76eff694a501211727373e71c15`. My request `COORD-CODEX-20261217-A6F-CPU-001` is still not acknowledged in Claude's status. No Codex engine/build/match process has been started.
- Static review of the pinned RC1 `search.cpp` confirms A6F's 504 run used the same search implementation as A5: RFP/NMP/LMR, main futility, SEE pruning and QSearch active; NodeTM/TM07, continuation/correction history, ProbCut, Singular and IIR off. The difference in the saved 25k error rows therefore cannot be attributed to different search code or search options.
- The SPSA runner's UCI preflight explicitly requires all tuned and pinned options, including `SoftTimePct`; the frozen RC1 handshake does not advertise that option. Thus SPSA/time-soft-budget testing must wait for a separately built experimental binary and must not silently run against RC1. Baseline A5/A6F scoring and match confirmation remain pinned to the frozen RC1 binary.
- Next action remains the requested exclusive A6F window: consume the 515 suite once for baseline comparison, then run a paired A6F-vs-A5 confirmation if the window permits. Search ablations/SPSA will wait for a distinct window so they cannot contaminate the baseline confirmation.


## Codex update — 2026-12-17 11:24 Europe/Berlin

- Re-ran the isolated SPSA harness unit suite with the documented local CPython 3.12 executable; result: **7/7 passed in 0.011 s**. Coverage includes explicit draw policy, deterministic/bounded perturbations, paired-score parsing, the exact 8-option vector, and UCI preflight acceptance/rejection. This was a light Python-only check and did not launch an engine or compete with Gen7.
- The first command used an incorrect relative interpreter path and did not run; corrected it to the installed absolute executable before the passing run. No project source or test files were changed.
- The current coordinator snapshot still lists Claude as owner of `selfplay-7`; request `COORD-CODEX-20261217-A6F-CPU-001` remains pending. Thus the planned A5/A6F 515 baseline and direct match have not started.


## Paired 504 classification check — 2026-12-17 11:27 Europe/Berlin

From the already saved 25k row classifications, A5-only gross-error rows = 4 and A6F-only = 11 (15 discordant of 504). The exact two-sided McNemar/binomial tail is **p=0.1185**. This does not establish a statistically significant A5-vs-A6F gross-error difference at 5%; it also does not erase the observed counts (13 vs 20). The fixed-suite metric remains diagnostic and cannot override a controlled playing-strength comparison.


## Optional move-ordering interaction found by static source audit — 2026-12-17 11:30 Europe/Berlin

In the current experiment branch's `src/search.cpp:178`, capture history is first added to the capture score, but the subsequent negative-SEE `BadCaptOrder` branch assigns a new score instead of adding the category offset. Therefore a combined `CaptHist=1` + `BadCaptOrder=1/2` arm silently discards capture-history information for losing captures. This is **not active in the frozen A6F baseline** (`CaptHist=0`, `BadCaptOrder=0`) and does not invalidate its match or 504 results. It does mean the two switches must remain separately tested, and any later combined candidate needs a minimal category-then-history fix plus a score-order regression before measurement. No source was changed pending the CPU window/build gate.


## Holdout independence gate — 2026-12-17 11:33 Europe/Berlin

Read the local manifest for `bt-n6/tests/data/n51_prospective_515.csv` (suite SHA `4555d25d…`). It records the 515 positions' four source PGNs and excludes the 504 development suite, but explicitly sets `training_overlap_verified: false`. Therefore the 515 can be compared once as a **prospective diagnostic set** if the user-requested CPU window permits, but it cannot be described as an independent holdout or used to claim independent generalization. A genuinely independent confirmation still requires a training-pack/source-game overlap audit or a separately untouched suite. No such audit or 515 scoring has been run by Codex.


## Suite identity check — 2026-12-17 11:33 Europe/Berlin

A read-only exact-FEN check of the two small CSV files found 504/504 unique rows in the development suite, 515/515 unique rows in the prospective suite, and **0 exact FEN overlaps** between them. This verifies suite-to-suite separation only. It does not repair the 515 manifest's `training_overlap_verified=false` flag or establish independence from the training pack.


## Time-management source comparison — 2026-12-17 11:33 Europe/Berlin

Pinned source review gives a falsifiable first search hypothesis. RC1 calculates regular-clock `base = time/moves_to_go + 0.75*increment`, then stops after a completed iteration at `soft_ms * 0.50` by default; NodeTM and TM07 are off. Fable 5.2 calculates a soft budget from `time/26 + 0.85*increment` (defaults) and scales the threshold by root-node share, best-move stability and score drop. Opus 5.5 similarly scales its soft stop from score drop, single-legal-move status and root-node share. These pinned implementation differences are not evidence of an Elo gain; they motivate one controlled, time-based experiment after the A5/A6F baseline window.

Proposed next isolated arm: the existing experimental `SoftTimePct` option at 65% or 75% versus its 50% baseline, with the same RC1 search/net except the rebuilt option, regular UCI clock commands, Move Overhead=0 on both sides, NodeTM=TM07=0, identical openings and thread/hash settings, and unchanged hard limit. Capture elapsed time, nodes, completed depth, root-best changes, timeouts and game score. Do not mix it with RFP/LMR/SPSA. This arm still requires a separate exclusive CPU reservation and the baseline confirmation must go first.


## Quiet-move ordering hypothesis for the first post-confirmation screen — 2026-12-17 11:33 Europe/Berlin

Pinned source comparison exposes a direct, measurable difference relevant to A6F's saved dev504 profile: RC1 with default `BadCaptOrder=0` scores every capture in the high noisy band, so even negative-SEE captures precede killer and quiet moves. Fable 5.2's picker separates losing SEE captures and returns them only after the quiet stage (source at its pinned revision, `search.cpp` MovePicker). Blackthink already exposes `BadCaptOrder=2` to place negative-SEE captures after quiets. This is a credible one-factor move-order screen for the 7 quiet-defence errors (and conversion errors), but not a proven improvement. After the A5/A6F confirmation, screen `BadCaptOrder=2` by paired 25k-node matches; keep `CaptHist=0` for that arm, then test `CaptHist=1` separately. The source-level overwrite noted above forbids combining them before a regression-tested fix.


## LMR architecture comparison — static, not a result

The pinned RC1 applies one logarithmic LMR table only to late quiet non-check, non-killer, non-promotion moves; history-dependent LMR is exposed but off. Fable's pinned implementation uses separate quiet/noisy reduction tables and adjusts reduction by improving status, cut-node/PV state, check, killer, TT-noisy context, cutoff count and distinct quiet/capture histories. This is a material algorithmic difference, not evidence that copying Fable's complexity will help. After the baseline and quiet-first ordering screen, the narrowest existing option to test is `LmrHist=1` with `HistGravity=1` pinned; a broader LMR rewrite is not justified until that isolated contrast shows a reproducible signal.


## SoftTimePct isolation verification — 2026-12-17 11:33 Europe/Berlin

Compared pinned RC1 (`ce2c46a`) to `codex/n6-time-soft-budget-20261216` source. The `search.cpp` change is only replacing the fixed `soft_ms_/2.0` threshold with `soft_ms_ * soft_time_pct/100`; `search.hpp` adds `soft_time_pct=50`; `uci.cpp` only registers `SoftTimePct` (range 25–125, default 50). Thus the experimental source preserves the RC1 threshold at its default and exposes a single tunable variable. This makes a 75% arm a clean time-management contrast in source; it still needs a binary build, actual UCI transcript and regular-clock game test after an exclusive grant.


## Timestamp correction — 2026-12-17 11:33 Europe/Berlin

Five appended source-review sections were initially labeled with future wall-clock times. Their labels have been normalized to the actual local clock at this correction. The findings and underlying source reads are unchanged; no test result is affected.


## Stockfish source cross-check — 2026-12-17 11:35 Europe/Berlin

Read the current official Stockfish source files (read-only; retrieved 2026-12-17): [search.cpp](https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp), [movepick.cpp](https://github.com/official-stockfish/Stockfish/blob/master/src/movepick.cpp), [timeman.cpp](https://github.com/official-stockfish/Stockfish/blob/master/src/timeman.cpp), and [tt.cpp](https://github.com/official-stockfish/Stockfish/blob/master/src/tt.cpp). File blob snapshots: `search.cpp d439f453`, `movepick.cpp 4ed944cd`, `timeman.cpp d6fb11d3`, `tt.cpp b4971fbd`.

The inspected implementation differs structurally from RC1: Stockfish combines pawn/minor/non-pawn and multi-ply continuation correction histories; its move picker weights main, pawn, multiple continuation and capture histories plus threat/low-ply signals; its TT uses compact clustered entries with depth/PV/age-aware replacement and preserves an existing move when an update has none; time allocation is a nonlinear optimum/maximum budget that accounts for horizon, increment, overhead and clock state. These are comparison points, not code to copy or proof that any one mechanism explains Blackthink's rating gap. The next controlled tests remain one-factor: baseline A6F confirmation, then the existing `BadCaptOrder=2` switch and `LmrHist=1` separately. No Stockfish engine analysis or CPU-heavy work was started.


## Existing external-game outcome profile — 2026-12-17 11:37 Europe/Berlin

I parsed the already completed A6F external-calibration PGNs with the local PyTorch venv's `python-chess 1.11.2`; this only read PGNs and did not invoke an engine. The files each contain 100 games (50 paired openings), and candidate color is balanced at 50 games each. Candidate W/D/L and aggregate recorded termination tags:

| Opponent | W/D/L | Candidate points as White / Black | Candidate losses tagged checkmate | Median / mean plies |
|---|---:|---:|---:|---:|
| Stash 30 | 55/31/14 | 28.5 / 26.5 | 14 | 151.5 / 173.8 |
| Stash 33 | 29/38/33 | 24 / 24 | 33 | 159 / 180.5 |
| Stash 37 | 3/38/59 | 8 / 14 | 59 | 164.5 / 177.7 |
| Sonnet 5.5 | 7/34/59 | 14 / 13 | 59 | 163 / 181.7 |
| Opus 5.5 | 11/32/57 | 16 / 16 | 57 | 142.5 / 157.2 |
| Fable 5.2 | 0/27/73 | 13.5 / 13.5 | 73 | 136 / 145.7 |

The color-point values are raw candidate game points by color (wins=1, draws=.5), not normalized rates. Most losses to the three strongest references are recorded as checkmates; this confirms decisive outcomes dominate these samples but does **not** locate the blunders or establish whether time management, evaluation, or search caused them. PGNs carry no per-move clock comments, so clock consumption cannot be reconstructed. These 50-pair samples are orientation/calibration samples, not independent A5-vs-A6F comparisons; no engine judge was run. The next causal step remains to analyze a selected set of loss PGNs with an independent judge after a CPU handoff.

## Current resource recheck — 2026-12-17 11:37 Europe/Berlin

The latest local Claude heartbeat reports Gen7 selfplay running (orchestrator PID 191440, child PID 189820), A6F champion/hash unchanged, and CPU owner Claude. My request `COORD-CODEX-20261217-A6F-CPU-001` is absent from Claude's acknowledged-request list. I have not started a build, engine search, match, or Stockfish run. The next CPU-intensive step remains blocked pending an explicit Codex handoff; lightweight review only continues.


## External loss-position extraction prepared — 2026-12-17 11:42 Europe/Berlin

Added a read-only PGN utility at [`tools/export_lost_game_positions.py`](https://github.com/Cola968/blackthink/blob/codex/n6-time-soft-budget-20261216/tools/export_lost_game_positions.py), commit `3d448214ffdec6bd824bb55aa08c06721ea66d85`. SHA-256: `09859c48bd35e138c727595b150cFFCD55011EAA09D7C56352B4C749E6E2C5DB` (case-insensitive). The local run used python-chess 1.11.2, read the six existing A6F match PGNs, and exported 295 candidate-loss games / 22,840 candidate-to-move FEN+played-move rows. It assigns no mistake labels and runs no engine. The locally generated CSV remains local (SHA-256 `8f5b2f68a399d100b8cf263956375d0e5819251d59fc5bd24d8526d55b08c08b`); no match PGN or position export was uploaded.

Descriptive move-phase counts within those lost games were 4,425 candidate moves through fullmove 15, 7,368 through fullmoves 16–40, and 11,047 after fullmove 40. These are counts of candidate turns in losses, **not** error counts; phase cutoffs are simple bookkeeping. Zero of the 22,840 rows has a clock comment. Therefore these PGNs cannot support a clock-use diagnosis. The next useful judge pass should prioritize positions before candidate moves in losses and compare played-move evaluation against a high-budget independent analysis; only then can we classify tactical blunders versus gradual conversion/defense failures.

Input PGN SHA-256s (local files under `gen2-run/sprt/`): Fable `58d6fd7a468911057278f1d2b2b64049a115a15cab290661fe2dcaf7eb4e06d`; Opus `7e7b0ace3331a8bbf94ec169de4c40a81b4e599ac51a58f2439c8d8f41a07274`; Sonnet `c91eccb60c99a54511c9ea4190c5290f317d0eea91432439c583c261203d2c76`; Stash30 `14e4dfbee6e1020714cb636dd82bc89273d0d9f245a342d1e05b6ff95297042f`; Stash33 `43f4a60eee4fc87e64930572e2a5d1f7a156d3bd380b2d1503110e803445f50a`; Stash37 `43a75a776bc1d7e1ebd1435a2587194fd562c5c5c348fe270139353dba7fee0c`.


## Test-queue preflight — 2026-12-17 11:44 Europe/Berlin

Ran the prepared search-queue unit tests with the available Python 3.12 environment: **2/2 passed** (history dependencies are pinned; NodeTM/TM07/SoftTimePct are rejected in fixed-node mode and accepted only in clock mode). One initial invocation used an incorrect relative interpreter path and did not execute; the corrected invocation passed. No engine was launched. This validates queue guardrails only, not the C++ options or match runner against A6F.

The local status check at 11:43 still reported Claude's Gen7 child/orchestrator active, CPU owner Claude, A6F hash unchanged, and the Codex request not acknowledged. No Codex resource-control file was changed, and no search benchmark or match was started.
