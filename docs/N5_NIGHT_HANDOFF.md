# Blackthink N5 night handoff

Updated: 2026-12-13 09:23 MEZ  
Development branch: `codex/n5-acceptance-w39`. `main` untouched. No release tag or Lichess deployment.

## Decision

Keep the frozen N5 network A/WDL15. C_R2 produced the best gross-error count in the 504-position diagnostic suite, but its direct paired game test against A did not establish non-inferiority or a strength gain. The 500-pair cap was reached **INCONCLUSIVE**, so A remains the safe reference.

The A + tested Syzygy root-probe package already exists at `_n5-check/build/n5/recovery/N5-WDL15-TB-offline/`. UCI loading was rechecked after the SPRT. This is an offline package, not a live configuration. The Syzygy adapter is experimental and root-only; the table files are external.

## Frozen baseline and artifact hashes

- bb33250 search engine: `_n5-check/build/n5/n5.exe`, SHA-256 `694076e667baa2789d6d9b23a6947d1bd777a626183d79d8e7ca419e105af09e`.
- A/WDL15 network: `_n5-check/build/n5/recovery/N5-WDL15-TB-offline/wdl-15.bnn`, SHA-256 `62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19`.
- Experimental Syzygy root-probe engine: `_n5-check/build/n5/recovery/N5-WDL15-TB-offline/blackthink.exe`, SHA-256 `6f8896a2e91d2990db3543f39e27ec35cec9d72b52e5d6f0173c961bc75aabd9`.
- External 3–5-man Syzygy tables: `..syzygy-345`; not embedded in the binary.
- Candidate B: `_n5-check/build/n5/recovery/training/B/B-final.bnn`, SHA-256 `f1b90868bf426c2082c38e85d5444ee33cf447e1782cf2b2aa264cd5823a5fbd`.
- Candidate C: `_n5-check/build/n5/recovery/training/C-targeted/runs/C-calibrated/C-calibrated.bnn`, SHA-256 `f02c24523092c14f14f199ced2878520100dd2c85aed1f2c67879b9d1c0232e6`.
- Candidate C_R2: `_n5-check/build/n5/recovery/training/C-targeted/runs/C_R2-calibrated/C_R2-calibrated.bnn`, SHA-256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`.

The C_R2 package was not selected. No files in the frozen A package were overwritten.

## NNUE diagnostic screen (not Elo)

Suite: `_n5-check/tests/data/n5_recovery_504.csv`, 504 unique positions, 84 per category, balanced by side. Same bb33250 search binary and settings; gross misses use the suite's independent verification threshold.

| Network | 25k nodes: gross / within 50 cp | 25k median NPS, depth | 12 ms: gross / within 50 cp | 12 ms median NPS, depth |
|---|---:|---:|---:|---:|
| A / WDL15 | 19 / 438 | 3,408,644; 8.32 | 16 / 445 | 3,380,206; 9.14 |
| B | 21 / 429 | 2,958,772; 8.23 | 18 / 437 | 3,130,972; 8.89 |
| C | 18 / 439 | 2,929,892; 8.24 | 18 / 436 | 3,129,388; 8.92 |
| C_R2 | **15 / 441** | 2,965,579; 8.27 | **11 / 445** | 3,075,160; 8.92 |

There was no fully evaluated independent 515-position holdout suite in the local test/docs/recovery artifacts. Do not present the 504 suite as an independent holdout or Elo result.

### Historical cases, diagnostic only

- A/WDL15: TroutBot selected f7f5 at 1.5M nodes and avoided it at 5M; Ray-bot selected b6a5 at both; COS8ys26-43 selected d2d4.
- B: Trout f7f5 at 1.5M, avoided at 5M; Ray b6a5 at both; COS d2d4; quick database dev 9/10, holdout 1/1.
- C: Trout f7f5 at 1.5M, avoided at 5M; Ray avoided b6a5 at both. The broader historical DB scan was skipped after the primary screen identified the 1.5M Trout miss.
- C_R2: Trout f7f5 at 1.5M, avoided at 5M; Ray b6a5 at both; COS d2d4; quick database dev 9/10, holdout 1/1.

No candidate was rejected solely due to one historical position.

## Direct paired time-SPRT: C_R2 versus A

- Runner: `_n5-check/tools/sprt.py`.
- State: `_n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.jsonl`.
- Log: `_n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.log`.
- PGN: `_n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.pgn`.
- Binary: same `n5.exe` for both arms; only EvalFile differs.
- Candidate: C_R2; baseline: A/WDL15. Threads=1, Hash=16, OwnBook=false, Move Overhead=0; `3+0.03`; paired colors/openings; `claim_draw=False`; max 500 pairs/1,000 games; H0 −10 Elo, H1 0 Elo, alpha=beta=.05, min 30 pairs.
- Final: 500 pairs, 1,000 games; W/D/L 218/552/230; pentanomial [21,131,210,115,23]; Elo −4.2, 95% CI [−18.2,+9.8]; LLR +0.16, bounds [−2.94,+2.94]; forfeits 0/0; 6,258 seconds.
- Verdict: **INCONCLUSIVE** at the pair cap; no H0/H1 crossing. A retained.
- State integrity after completion: 500 records, 500 distinct indices, zero duplicate records.
- One session-restart complication: after daemon restart the original runner continued while an attempted resume began. The duplicate resume was stopped. Duplicate rows for indices 171 and 172 were removed by the harness JSONL loader, which retained the first durable record for each. The single canonical run continued from 174 unique pairs to 500. No game from the clean final 500-pair state was replayed.

Reproduce/resume command from workspace root:

```powershell
$python = '..\qa-venv\Scripts\python.exe'
& $python _n5-check/tools/sprt.py --candidate _n5-check/build/n5/n5.exe --baseline _n5-check/build/n5/n5.exe --cand-opt EvalFile=_n5-check/build/n5/recovery/training/C-targeted/runs/C_R2-calibrated/C_R2-calibrated.bnn --base-opt EvalFile=_n5-check/build/n5/recovery/N5-WDL15-TB-offline/wdl-15.bnn --cand-opt Threads=1 --base-opt Threads=1 --cand-opt Hash=16 --base-opt Hash=16 --cand-opt OwnBook=false --base-opt OwnBook=false --cand-opt 'Move Overhead=0' --base-opt 'Move Overhead=0' --tc 3+0.03 --concurrency 1 --max-pairs 500 --min-pairs 30 --elo0 -10 --elo1 0 --alpha 0.05 --beta 0.05 --openings _n5-check/tools/openings/balanced_8ply.txt --state _n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.jsonl --pgn _n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.pgn
```

## Verification after selection

With the existing Syzygy-enabled A binary, UCI acknowledged:
- `info string EvalFile loaded: hidden 256`
- `info string SyzygyPath loaded`
- `readyok`

Settings: EvalFile=A/WDL15; SyzygyPath=`..syzygy-345`; Syzygy50MoveRule=true; Threads=1; Hash=16; OwnBook=false. The binary and network hashes above were rechecked. This was an option-load handshake, not a repeat of the Syzygy regression suite.

## TM07 patch and functional build (02:08 MEZ)

Local source changes in the isolated `_n5-check` worktree only:
- `src/search.hpp`: runtime `tm07` switch, default off.
- `src/uci.cpp`: tunable `TM07`, default 0.
- `src/search.cpp`: after completed depth ≥4, ordinary game-clock searches may scale the soft threshold on ≥40 cp score drops, best-move changes or aspiration fail-low; mate/tablebase score band excluded; configured hard deadline remains the ceiling; fixed-node searches do not use the dynamic scaling.
- `tests/test_search.cpp`: fixed-node result parity with TM07 on/off.
- `tests/test_uci.cpp`: option advertises disabled by default.
- Patch is committed on the development branch; `git diff --check` passed. Static Zen3/AVX2/LTO/PGO build passed; candidate `_n5-check/build/n5/tm07/candidate.exe`, SHA-256 `86c77d6b809927eb5f3a2b671afc85c9ba6badd366617988b8c31236d9b1abaa`. Explicit compiler: `llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe`, clang 23.1.7; stack reserve 32 MiB.
- Build gates passed: perft, search, futility, UCI, SEE. SEE differential: 632 captures across 400 positions, zero mismatches. Fresh UCI handshake loaded the hidden-256 EvalFile and reached `readyok`; TM07 option is present and defaults to 0.
- Fixed-node parity at 5,000 nodes with TM07 off/on is exact: bestmove e2e4, +8 cp, depth 5, 4,303 nodes, same PV. Short clock check returned e2e4 in 0.0467 s with ~0.198 s soft budget and 100 ms allowance. This is a focused boundary check, not broad time-management qualification.
- TM07 remains unqualified and default off pending an uncontended paired clock-SPRT.
- No GuardKingPressure, ThreatFutility, ThreatLMR, or ThreatOrdering implementation was found in the local source/branches searched; do not claim those are implemented. The tested Syzygy build is root-only and experimental.

## Resources and next actions

At 01:59 MEZ after the candidate-net SPRT:
- No `n5`, `blackthink`, or `fastchess` process remained.
- Six-second CPU sample showed no test engine; only unrelated low activity.
- GPU sample: 0%, 1,565 MiB, 42.23°C, 4.47/200 W.
- NNUE training/datagen were not run.

Next:
1. Build TM07 in a fresh isolated output folder using the explicit LLVM-Mingw `clang++.exe` path and static Zen3/AVX2/LTO/PGO flags; never overwrite bb33250 or the A package.
2. Run focused build/functional tests, confirm fixed-node parity and timed hard-limit behavior. If these pass, run one separate time SPRT against bb33250 with A/WDL15; keep TM07 off if negative/inconclusive.
3. Only then consider GuardKingPressure / null-move threat awareness as separate candidates; do not combine multiple untested changes.
4. Claude owns N6 and independent search follow-up. No overlapping tests or edits to the same files.
5. Keep updating `docs/V0.5/N5-NIGHT-STATUS.md` every 15 minutes on this dev branch.
6. No release, tag, main-branch change, Lichess deployment, production datagen, or new NNUE training without the user's express approval.


## TM07 clock-SPRT pause and restart instructions

At 02:08 MEZ, two external `bt-n51-night3` workers (PIDs 9076 and 21188; unknown owner) were still CPU-active. Six-second process CPU-time deltas were +2.97 s and +2.92 s respectively. I stopped my own candidate test rather than compete. The candidate engine/test runner is gone; do not terminate or alter the external jobs.

Two preliminary paired games (four games total) completed before the pause and are stored in:
- State: `_n5-check/build/n5/tm07/TM07-vs-bb33250-time-sprt-3s.jsonl`
- These two pairs are **CONTENDED / EXCLUDED**. Preserve as audit evidence, but do not use them in the clean SPRT or any Elo calculation.

When both external processes exit naturally and a fresh CPU sample confirms no major competitor:
- Start a new run with a fresh state, PGN, and log under names `TM07-vs-bb33250-time-sprt-3s-clean.*`.
- Compare candidate `candidate.exe` with `n5.exe`, both WDL15, Threads=1, Hash=16, OwnBook=false, Move Overhead=0, paired `3+0.03`, `claim_draw=False`, max 500 pairs, min 30, H0=-10 Elo, H1=0 Elo, alpha=beta=.05.
- Candidate arm sets `TM07=1`; baseline retains default `TM07=0`. Use a new state file; never resume the two contended pairs.
- Record verdict and full W/D/L, pentanomial, LLR, Elo interval, forfeits, settings. At a valid H0/H1 crossing stop; at cap without crossing mark INCONCLUSIVE. Keep TM07 off unless H1 is accepted.
- No active clean TM07 SPRT at this handoff timestamp. No tag, main change, or Lichess deployment.


## Resource checkpoint — 02:23 MEZ

A fresh six-second sample still shows external `bt-n51-night3` PID 9076 (+2.77 CPU s) and PID 21188 (+3.16 CPU s). Ownership is unknown. They remain untouched. No own engine/game/test process is active. The two pairs in the non-clean TM07 state remain preserved as contended evidence and excluded from Elo. Wait for these external workers to finish naturally; then take a fresh whole-process CPU sample before starting the clean SPRT described above. If load does not clear by the available deadline, hand TM07 off as UNQUALIFIED / default-off.


## Checkpoint — 02:38 MEZ

Latest sample: external `bt-n51-night3` PID 9076 (+3.08 CPU s / 6 s) and PID 21188 (+2.88 CPU s / 6 s). They are left untouched. No own `fastchess`, `n5`, or candidate process remains. TM07 is functionally gated but **not game-strength-qualified**. Two preliminary pairs are excluded as contended. GuardKingPressure source was not present in the local development branch or found through repository search; do not synthesize and test it during current competing work. Next action remains: wait for external worker completion, take fresh system CPU sample, then run only a clean new-state TM07 SPRT. 


## Resource checkpoint — 02:53 MEZ

Still active: external `bt-n51-night3` PIDs 9076 (+2.73 CPU s / 6 s) and 21188 (+3.16 CPU s / 6 s). GPU was 0%, 1,565 MiB, 42.64°C, 4.45/200 W. Total CPU counter unavailable. No own engine/test process is active. Continue to defer the time-SPRT until the external work is done and a fresh sample confirms availability.


## Resource checkpoint — 03:08 MEZ

Still active: `bt-n51-night3` PID 9076 (+3.06 CPU s/6 s) and PID 21188 (+2.83 CPU s/6 s). GPU: 0%, 1,568 MiB, 42.74°C, 4.52/200 W. No own engine/test process active. Do not start the time-based SPRT while those workers run. Recheck after they exit and require an uncontended CPU sample before starting with fresh clean state/PGN/log files.


## Resource checkpoint — 03:23 MEZ

Still active: `bt-n51-night3` PID 9076 (+2.88 CPU s/6 s) and PID 21188 (+3.06 CPU s/6 s); ownership and command line remain inaccessible. GPU: 0%, 1,568 MiB, 42.37°C, 4.41/200 W. No own engine/test process active. The TM07 clean state/PGN/log files have not been created or started; use a new suffix after external tasks finish.


## Resource checkpoint — 03:38 MEZ

Still active: `bt-n51-night3` PID 9076 (+3.25 CPU s/6 s) and PID 21188 (+2.70 CPU s/6 s). GPU: 0%, 1,568 MiB, 42.18°C, 4.45/200 W; total CPU counter unavailable. No own engine/test process active. Do not mix or resume the two contended preliminary pairs; use fresh clean state/PGN/log files only after the external queue exits.


## Resource checkpoint — 03:53 MEZ

Still active: `bt-n51-night3` PID 9076 (+2.97 CPU s/6 s) and PID 21188 (+2.92 CPU s/6 s). GPU snapshot 0%, 1,566 MiB, 42.16°C, 4.57/200 W. No own engine/test process active. Keep waiting for the external queue; if it is not done by the window end, hand TM07 over as unqualified/default-off.


## Resource checkpoint — 04:08 MEZ

Still active: `bt-n51-night3` PID 9076 (+2.94 CPU s/6 s) and PID 21188 (+3.02 CPU s/6 s). GPU snapshot 0%, 1,567 MiB, 42.21°C, 4.43/200 W. Total CPU counter unavailable. No own engine/test process active. Do not mix the initial contended pairs into a new TM07 run; begin with fresh state/PGN/log only after external work ends.


## Resource checkpoint — 04:23 MEZ

External `bt-n51-night3` PIDs 9076 (+2.81 CPU s/6 s) and 21188 (+3.11 CPU s/6 s) are still active. GPU: 0% utilization, 1,588 MiB, 43.59°C, 28.84/200 W at snapshot; this session started no GPU work. Total CPU counter unavailable. Continue holding the SPRT until external work completes and system load is checked.


## Resource checkpoint — 04:38 MEZ

The previous PIDs 9076/21188 are no longer listed. New `bt-n51-night3` PIDs 164 and 4292 began around 04:32 MEZ and remain active, each consuming about 3 CPU seconds per six-second sample. This appears to be continued/automatically restarted external work, so keep the clean TM07 SPRT paused. GPU: 0%, 1,566 MiB, 42.82°C, 4.55/200 W. No own engine/test process active.


## Resource checkpoint — 04:53 MEZ

Active external processes: `bt-n51-night3` PID 164 (+3.03 CPU s/6 s), PID 4292 (+2.89 CPU s/6 s). GPU 0%, 1,568 MiB, 42.71°C, 4.49/200 W. Total CPU counter unavailable. No own engine/test process active. Await actual completion; these jobs can restart under new PIDs, so check by process name as well as previous PIDs before starting the clean run.


## Resource checkpoint — 05:23 MEZ

External `bt-n51-night3` PID 164 (+3.19 CPU s/6 s) and PID 4292 (+2.78 CPU s/6 s) remain active. GPU was 1%, 1,566 MiB, 42.34°C, 4.61/200 W. Total CPU counter unavailable. No own engine/test process active. Do not start a time-SPRT while the external workers remain active.


## Resource checkpoint — 05:53 MEZ

External `bt-n51-night3` PID 164 (+2.72 CPU s/6 s) and PID 4292 (+3.25 CPU s/6 s) remain active. GPU: 0%, 1,566 MiB, 42.21°C, 4.52/200 W. Total CPU counter unavailable. No own engine/test process active. Keep TM07's time-SPRT paused. Corrected the earlier handoff typo.


## Resource checkpoint — 06:08 MEZ

External `bt-n51-night3` PIDs rotated again; current active PIDs are 17096 (+2.91 CPU s/6 s) and 18948 (+2.97 CPU s/6 s). GPU 0%, 1,566 MiB, 42.18°C, 4.54/200 W. No own engine/test process active. Treat the worker family as active and do not start a time-SPRT until all instances naturally exit.


## Resource checkpoint — 06:23 MEZ

External `bt-n51-night3` PID 17096 (+2.81 CPU s/6 s) and PID 18948 (+3.14 CPU s/6 s) are active. GPU was 1%, 1,566 MiB, 42.26°C, 4.84/200 W. Total CPU counter unavailable. No own engine/test process active; clean TM07 SPRT remains paused.


## Resource checkpoint — 07:38 MEZ

Active external family: `bt-n51-night3`, PIDs 17096 (+3.00 CPU s/6 s) and 18948 (+2.88 CPU s/6 s). GPU: 0%, 1,566 MiB, 42.23°C, 4.53/200 W. Total CPU counter unavailable. No own engine/test process active. Do not start a clean TM07 SPRT until all instances of this family and other competing tests have ended.


## Resource checkpoint — 07:53 MEZ

Active external workers: `bt-n51-night3` PID 17096 (+3.02 CPU s/6 s), PID 18948 (+2.89 CPU s/6 s). GPU: 0%, 1,566 MiB, 42.32°C, 4.57/200 W. Total CPU counter unavailable. No own engine/test process active. Keep the clean TM07 SPRT paused pending worker family completion.


## Resource checkpoint — 08:23 MEZ

Still active: `bt-n51-night3` PID 17096 (+2.91 CPU s/6 s) and PID 18948 (+3.03 CPU s/6 s). GPU 0%, 1,569 MiB, 42.23°C, 4.62/200 W. No own engine/test process active. The TM07 clock-SPRT remains pending and must start with clean state files if/when the external process family exits.


## Resource checkpoint — 08:38 MEZ

Current external `bt-n51-night3` PIDs 6068 (+3.08 CPU s/6 s) and 30152 (+2.84 CPU s/6 s) remain active. GPU 0%, 1,569 MiB, 41.81°C, 4.55/200 W. Total CPU counter unavailable. No own engine/test process active. Less than two hours remain; start the clean SPRT only if the external queue clears promptly and a meaningful run can complete, otherwise record it as NOT RUN due resource contention.


## Resource checkpoint — 08:53 MEZ

Active external `bt-n51-night3` PIDs 6068 (+2.89 CPU s/6 s) and 30152 (+2.95 CPU s/6 s). GPU 0%, 1,567 MiB, 40.59°C, 4.57/200 W. No own engine/test process active. About 1h37 remains; if external work does not end promptly, report TM07 clock-SPRT as NOT RUN due resource contention and hand off the clean-state instructions.


## Resource checkpoint — 09:23 MEZ

External `bt-n51-night3` PID 6068 (+2.94 CPU s/6 s) and PID 30152 (+2.95 CPU s/6 s) remain active. GPU: 0%, 1,312 MiB, 41.09°C, 4.45/200 W. No own engine/test process active. With about 67 minutes left, only start TM07's clean clock-SPRT if the queue clears immediately and a valid decision is realistic; otherwise mark it NOT RUN due resource contention.


## Resource checkpoint — 09:33 MEZ

The active external `bt-n51-night3` processes remain PID 6068 (+2.83 CPU s/6 s) and PID 30152 (+3.12 CPU s/6 s). GPU snapshot 0%, 1,311 MiB, 41.52°C, 4.52/200 W. No Codex engine, fastchess, training or datagen process is active. The clean TM07 clock-SPRT remains unstarted; the two early contended pairs remain excluded. Given the remaining window, mark TM07 unqualified/default-off if CPU competition persists.


## Resource checkpoint — 09:47 MEZ

External `bt-n51-night3` PIDs 6068 and 30152 remain active (09:45 six-second CPU deltas: +3.03/+2.83 s). GPU snapshot 0%, 1,311 MiB, 41.52°C, 4.46/200 W. No Codex engine/build/test/training process is active. The TM07 clean-state clock-SPRT has not run; prior two pairs are excluded. Keep TM07 default-off and unqualified unless the competing work ends with sufficient time for a valid run.


## Clean TM07 clock-SPRT — started 09:51:48 MEZ

After external CPU workers exited, a clean run began with new state/PGN/log files: `_n5-check/build/n5/tm07/TM07-vs-bb33250-time-sprt-3s-clean.{jsonl,pgn,log}`. Frozen `n5.exe` with WDL15 in both arms; only candidate option TM07=1 differs. Threads=1, Hash=16, OwnBook=false, Move Overhead=0; paired `3+0.03`, concurrency=1, balanced 400-opening file, `claim_draw=False`; H0 −10 Elo, H1 0, alpha=beta=.05, max 500 pairs, min 30. At 10:01:46, 31 unique pairs had been durably saved; the runner was still active and had not reported a decision. A final result is pending. The separate prior contended run is excluded entirely.


## Clean SPRT checkpoint — 10:17 MEZ

The fresh TM07 time-SPRT is running, and the external `bt-n51-night3` load has not reappeared. At 10:16:31, 80 unique pair records are durable in the clean JSONL. Six-second CPU sample shows the two test engines only (~3 s each); no competing engine/test process detected. No sequential boundary has been reported, so this is not a pass. At the final handoff, either record the runner's completed decision or stop cleanly before 10:30, preserve the JSONL/PGN/log and report INCONCLUSIVE if no valid H0/H1 crossing. A remains selected unless the runner accepts H1.


## Final overnight test status — 10:27 MEZ

The fresh TM07 time-SPRT ended at the work-window cutoff after 111 complete durable pairs / 222 games; the 500-pair cap was not reached. Final `sprt.py` replay from the JSONL: W/D/L 57/117/48; penta [4,24,51,23,9]; Elo +14.1, 95% CI [−16.3,+44.7]; LLR +0.79, bounds [−2.94,+2.94]; forfeits 0/0; verdict **INCONCLUSIVE**. No H0/H1 crossing. Earlier contended pairs remain excluded. Fresh state, PGN and summary are at `_n5-check/build/n5/tm07/TM07-vs-bb33250-time-sprt-3s-clean.jsonl`, `.pgn`, and `-summary.log`; all 111 records are included in the regenerated PGN. Leave TM07 default-off pending an adequately powered clean completion. No own engine/test process remains. No release tag, deployment, main modification, training, or datagen was performed. Selected reference stays bb33250 + WDL15, with experimental root-only Syzygy package as described above.


## Claude search-queue readout and resumed TM07 test — 10:44 MEZ

I read Claude's `claude/n51-night` status and the local raw logs at `..\\n51-night-2026-12-12\\sprt`; no eligible winner is confirmed:

| Candidate | Completed evidence | Decision |
|---|---|---|
| TM07 | 500 pairs / 1,000 games, 215/598/187, +9.7 Elo, 95% CI [−3.2,+22.7], LLR +0.93 | INCONCLUSIVE |
| GuardKingPressure=2 | H0 accepted at pair 274; 73/337/138, −41.4 Elo [−60.3,−22.7], LLR −2.98 | REJECT |
| ThreatOrdering | 500 pairs / 1,000 games, 208/612/180, +9.7 Elo [−4.0,+23.5], LLR +0.83 | INCONCLUSIVE |
| ThreatLMR | 280 pairs before timed cutoff, 111/352/97, +8.7 Elo [−8.8,+26.2], LLR +0.43 | PRELIMINARY / INCONCLUSIVE |

GuardKingPressure=1, ThreatFutility, CorrHist, Singular, IIR and GuardRootLMR were skipped for time. Claude's concurrency calibration recommended safe concurrency=1; do not mix these tests with other game jobs.

The TM07 Clean-SPRT was resumed at 10:40:17 from the unchanged 111-pair JSONL, with all original settings and `max-pairs=500`. No records were dropped; it had reached 124 pairs by 10:44:11. Results remain pending in `_n5-check/build/n5/tm07/TM07-vs-bb33250-time-sprt-3s-clean.jsonl`; active run log is `...-clean-resume.log`, PGN `...-clean.pgn`. The earlier 4 contended games are not in the state.

N5.1 acceptance remains blocked: C_R2 only has 504-suite diagnostic gains (15/504 at 25k nodes; 11/504 at 12 ms), with its direct 500-pair test vs A INCONCLUSIVE at −4.2 Elo [−18.2,+9.8]. No independent 515-position scored suite was found. The Syzygy root-probe build passed the independent 109-position WDL/DTZ/50-move gate and core technical gates (Perft/Search/UCI, 256 random recovery games / 178,428 checks / 0 errors, SEE 632 captures / 0 mismatches, SMP 1/2/4), but the historical tactical regression still fails TroutBot at 1.5M, Ray-bot at both budgets and COS8ys26-43. It is not a release-approved full in-search Syzygy engine. Do not select or tag it as qualified; keep the local offline package only.


## TM07 continuation status — 10:59 MEZ

The Clean-SPRT was resumed, not restarted, from the original 111 durable pairs. The exact options remain candidate TM07=1 vs baseline default 0, same WDL15, Threads=1, Hash=16, OwnBook=false, Move Overhead=0, 3+0.03, concurrency 1, same 400 balanced openings, `claim_draw=False`, H0 −10/H1 0, alpha=beta=.05, max 500, min 30. At 10:58:50, 170 unique pairs were durable. Only the two matchup engines are active. Rough completion ETA at recent throughput: ~100 min or earlier on a boundary.

Claude raw-data results and source are at `claude/n51-night`, `docs/V0.5/CLAUDE-NIGHT-STATUS.md`, and locally `..\\n51-night-2026-12-12\\sprt\\{tm07,guardkp2,threat-ordering,threat-lmr}.{log,done.json}`. TM07 500 pairs: INCONCLUSIVE, +9.7 Elo [−3.2,+22.7], LLR +0.93. ThreatOrdering 500: INCONCLUSIVE, +9.7 [−4.0,+23.5], LLR +0.83. GuardKingPressure=2: H0 accepted, −41.4 [−60.3,−22.7], reject. ThreatLMR: preliminary 280 pairs, +8.7 [−8.8,+26.2], LLR +0.43, timeout. Other options skipped.

After current SPRT resolves, prepare only the specified experimental combined candidate (TM07 if not H0-rejected, ThreatOrdering, ThreatLMR, Syzygy root-only); GuardKingPressure off; CorrHist/Singular/IIR deferred. Reuse 504 suite results where they are directly applicable, otherwise run one diagnostic pass. No independent scored 515 holdout was found. Existing root Syzygy gate: 109 WDL/DTZ/50-move positions passed; historical regression remains FAIL on TroutBot at 1.5M, Ray-bot at both budgets, and COS8ys26-43. Therefore the N5.1 acceptance gates are not currently satisfied, and no release package can be represented as accepted. Don't tag, deploy, or move `main`.


## TM07 checkpoint — 11:14 MEZ

The existing clean SPRT remains active from the saved 111-pair checkpoint, without changing settings. At 11:13:42, 218/500 pairs were durable. Only the two SPRT engines are active among chess-test processes. An unrelated `RobloxPlayerBeta` process was CPU-heavy (+9.69 CPU s/6 s at 11:12:57) and is untouched; note potential time-control noise. No H0/H1 decision yet. Estimated 94 minutes to the 500-pair cap at recent throughput (~3 pairs/min), unless a bound is reached first.

After its normal outcome, proceed to the experimental combined candidate per latest user direction (eligible TM07, ThreatOrdering, ThreatLMR, Syzygy root integration; GuardKingPressure=0; CorrHist/Singular/IIR deferred). Evaluate WDL15/C_R2 on the 504 suite at 25k nodes and 12 ms; the independently scored 515 suite is currently absent. If no independent suite is found, record the acceptance gap, do not manufacture a PASS. Then one overall candidate-vs-bb33250+WDL15 time-SPRT and one necessary regression run. Release freeze only on all gates; wait for explicit deployment approval.


## TM07 continuation checkpoint — 11:27 MEZ

The existing clean state has 259 durable, unique pairs of the 500-pair limit. No options or parameters changed. Latest runner checkpoint at 240 pairs: 480 games, W/D/L 112/270/98; penta [9,50,112,56,13]; +10.1 Elo, 95% CI [−9.6,+29.9], LLR +1.49 (−2.94,+2.94), forfeits candidate/baseline 2/0. No boundary crossed. Candidate forfeits remain included. The recent sample found no active competing chess test and no Roblox load at sample time. Continue to ordinary SPRT decision or 500 pairs.

The post-test N5.1 tasks are now clarified: use only the specified combined experimental candidate with eligible TM07, ThreatOrdering and ThreatLMR, add existing tested root-only Syzygy adapter, guard king feature off, CorrHist/Singular/IIR deferred. Reuse 504 suite data if valid for that binary, otherwise run one diagnostic pass at 25k and 12 ms for WDL15/C_R2. No independent scored holdout is present yet. Run one whole-candidate SPRT vs frozen bb33250+WDL15 and one required regression pass; don't start duplicate experiments. Do not tag/deploy until all acceptance gates pass and user approves.


## TM07 continuation checkpoint — 11:42 MEZ

The Clean-SPRT is running from the original 111-pair checkpoint with the same configuration, now at 307/500 durable pairs. The 300-pair report is W/D/L 133/342/125, penta [11,65,144,65,15], +4.6 Elo [−12.7,+22.0], LLR +1.23 (−2.94,+2.94), forfeits 2/0. No boundary crossed; both candidate time-forfeits are retained. The last process check found only the two test engines among chess tests and no Roblox process.

No N5.1 candidate build or diagnostic run has started while this SPRT is active. Upon completion, continue the stated post-test plan; no new workarounds or parameter changes.
