# N6 A5 reference-source comparison and ablation preparation

**Updated:** 2026-12-16 21:55 Europe/Berlin  
**Scope:** static review only; no build, engine search, SPSA, training, or match was started.  
**Working branch:** `codex/n6-time-soft-budget-20261216`  
**Frozen source basis:** Blackthink RC1 `ce2c46a22b145a1c72c045e2d48e13d146b188cf`; current champion net `h512-a5.bnn`, SHA-256 `9d1bf0e58a224f9d66883c68adb0df523a7f3b4c6f2f39495f49e2d3488d5b67`; packaged engine SHA-256 `d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58`.

## Coordination and resources

Claude acknowledged Codex requests in `ACK-CLAUDE-20261216-2140-01` and explicitly confirmed reading `gen2-run/auto/codex_status.json`. Claude owns CPU for Gen6 selfplay and QC. The first exclusive Codex window is reserved **only** for independent A5 confirmation, after QC and actual owner handoff; up to 4,500 seconds. No Codex CPU/GPU process is active. The A5 confirmation must finish or be reported inconclusive before any ablation screen begins. The orchestrator owns PAUSE/CODEX_WINDOW and resource files; Codex will not create, remove, or override them.

Claude reports all prior tests used `claim_draw=true`; Codex will match that setting. The existing external A5 results are evidence about the gap, not an independent Codex confirmation.

## Reference versions and source licensing

The comparison uses actual pinned source revisions, not feature-name checklists:

- [Blackthink RC1 search.cpp](https://github.com/Cola968/blackthink/blob/ce2c46a22b145a1c72c045e2d48e13d146b188cf/src/search.cpp), [NNUE](https://github.com/Cola968/blackthink/blob/ce2c46a22b145a1c72c045e2d48e13d146b188cf/src/nnue.cpp), [TT](https://github.com/Cola968/blackthink/blob/ce2c46a22b145a1c72c045e2d48e13d146b188cf/src/tt.hpp).
- [Fable 5.2 search.cpp](https://github.com/stevemaughan/fable-5.2-chess-24hrs/blob/a86af484bbbbc2aca7f2e9fe2d5be168e0ab4f55/source/src/search.cpp), [NNUE](https://github.com/stevemaughan/fable-5.2-chess-24hrs/blob/a86af484bbbbc2aca7f2e9fe2d5be168e0ab4f55/source/src/nnue.cpp), [TT](https://github.com/stevemaughan/fable-5.2-chess-24hrs/blob/a86af484bbbbc2aca7f2e9fe2d5be168e0ab4f55/source/src/tt.h).
- [Opus 5.5 search.cpp](https://github.com/stevemaughan/opus-5.5-chess-24hrs/blob/ff88a2b5ac8c05b78c82157abd605c51b88a05cd/source/src/search.cpp), [NNUE](https://github.com/stevemaughan/opus-5.5-chess-24hrs/blob/ff88a2b5ac8c05b78c82157abd605c51b88a05cd/source/src/nnue.cpp), [TT](https://github.com/stevemaughan/opus-5.5-chess-24hrs/blob/ff88a2b5ac8c05b78c82157abd605c51b88a05cd/source/src/tt.h).
- [Sonnet 5.5 search.h](https://github.com/stevemaughan/sonnet-5.5-chess-24hrs/blob/297c73888d24600b8d99b7ea157c72013e70e7d9/source/src/search.h), [position.h](https://github.com/stevemaughan/sonnet-5.5-chess-24hrs/blob/297c73888d24600b8d99b7ea157c72013e70e7d9/source/src/position.h).

GitHub repository metadata reports no license for Fable, Opus, or Sonnet. This work is a read-only algorithmic comparison; no source fragments, constants, or weights are copied. Any future implementation will be independently written and checked against project licensing requirements.

## Measured A5 evidence inspected

Local Gen2 artifacts identify A5 as the active champion. Its internal confirmation against C4 was H1 at 334 decision pairs (SPRT replay: 341 completed pairs), +29.7 Elo [ +9.0, +50.6 ]; 3+0.03 was H1 at 300 pairs, +30.2 [ +9.1, +51.5 ], zero forfeits. These are Claude's results, not Codex's independent replication.

The six external A5 samples each contain 50 pairs / 100 games at 10+0.1, one engine thread and 64 MB Hash:
- Sonnet 5.5: 3/17/80, −354.5 Elo [−441.7,−291.9].
- Opus 5.5: 2/16/82, −381.7 [−475.5,−316.5].
- Fable 5.2: 0/9/91, −530.7 [−727.1,−436.4].
- Stash 30/33/37: +85.0 / −88.7 / −275.5 Elo in their short samples.

PGNs parse cleanly (100 games each) but contain **no `%clk` or `%emt` annotations**. Thus they permit move/result and termination analysis, not a reconstruction of actual per-move clock use or the first decisive evaluation swing. Most losses ended by checkmate (Fable 91, Opus 84, Sonnet 83); this alone does not distinguish an early blunder from gradual deterioration. A later Stockfish-judge pass requires an agreed CPU slot.

The logged external command settings show A5 used the same Blackthink executable with `EvalFile=A5`, `Hash=64`, `Threads=1`; reference engines used `Hash=64`, `Threads=1`. There were 8 concurrently played games, balanced 8-ply openings, 50 pairs, and `claim_draw=true`. No explicit `Move Overhead=0` appears in the log. This is a material condition to record for future comparisons, not grounds to discard these results.

## Static source findings

### Time allocation — highest-priority falsifiable gap

Blackthink's regular-clock path in RC1 `Search::run()` computes soft allocation as approximately `time / mtg + 0.75 * increment`, then stops after a completed iteration at **half** that soft value, multiplied by optional NodeTM/TM07 factors. The exact test is `elapsed >= soft_ms / 2 * tm_scale`. Both NodeTM and TM07 default to off in the RC1 UCI parameter table. Fixed-`movetime` searches do not exercise this dynamic path.

For 10+0.1, default 30 moves-to-go and 30 ms engine overhead, the static calculation gives roughly 408 ms soft allocation and a nominal stop threshold around 204 ms before dynamic scaling. This is code-derived, **not measured clock consumption**.

The pinned references use different, explicit adaptive schemes:
- Fable derives soft time from a configurable divisor/increment, then scales by root-node share, best-move stability and score drop; default `tmSoftDiv=26`, `tmIncPct=85`.
- Opus estimates usable time across the horizon (including overhead/increment), then scales its soft stop by stability, score drops, single-legal-move status and root-node share.
- Sonnet has tunable `TimeDiv=18`, `IncPct=90`, soft/hard caps, and a `StopFracPct=70` factor plus stability/root-move adaptation.

These are not equivalent time controls and do not prove an Elo cause. But the Blackthink half-soft stop is a specific implementation difference with a plausible connection to its lower measured depth and 14% lower node throughput per second on H512. The first time-management experiment must wait until after A5 confirmation and use regular `go wtime/btime`, not `go movetime`. Compare the current default to the already prepared `SoftTimePct` branch candidate in separate paired time tests, explicitly logging actual elapsed time, nodes, completed depth, best-move changes, and forfeits. Do not combine with search-option changes.

### Search / move ordering

RC1 always runs PVS/alpha-beta, LMR, NMP, RFP, main futility, SEE pruning and quiescence. Its UCI defaults include `HistGravity=1`, `Futility=1`, `SEEPrune=1`; RFP/NMP/LMR are parameterized rather than exposed as simple on/off switches. `ProbCut`, `Singular`, `IIR`, `LMP`, `ContHist`, `CaptHist`, `BadCaptOrder`, threat ordering and dynamic NodeTM/TM07 are default-off. `Razoring` is default-off and should not be re-tested as a default ablation.

Blackthink quiet ordering is main history plus optional continuation history; captures are MVV-LVA plus optional capture history. Negative-SEE captures remain in the noisy stage unless `BadCaptOrder` is enabled. Thus “available in source” differs from “active in measured A5.” Fable's picker separates TT, good noisy, killer, history-ranked quiets and bad noisy moves; its quiet history conditions on threats and includes pawn, continuation (multiple plies), counter and evaluation-difference signals. Opus and Sonnet similarly combine multi-ply continuation and capture/main history with history-sensitive reductions and correction history. These implementations create candidates to evaluate, not evidence that Blackthink should import their values.

Already available historical evidence must be treated carefully: simple CorrHist and ContHist were not positive on earlier N5.1/C_R2 tests; Singular had three time forfeits; these do not substitute for an A5-specific test and must not be repeated unchanged without a concrete reason. The A5 ablation order should begin with a verified options/behavior preflight, then one-factor candidates, with any absent toggle implemented only in a diagnostic build. Candidate sequence: `BadCaptOrder=1`, `BadCaptOrder=2` (independent arms), `CaptHist=1`, `ContHist=1` with `HistGravity=1`, and existing options `ProbCut`, `Singular`, `IIR`, and time-management variants. Do not run these in the initial A5 confirmation window.

### TT / inference / move generation

Blackthink uses a 16-byte, single-entry-per-slot TT with full-key verification and halfmove-clock context; its two-atomic XOR representation is designed to reject torn SMP reads. It stores no reusable static evaluation. Fable uses 3-entry clusters and stores eval/score/move; Opus uses 3-entry clusters with eval and prefetch; Sonnet uses 5-entry aligned clusters with eval and prefetch. Their partial signatures and replacement policies trade key strength for associativity and cached-eval throughput. Blackthink has more key context and a compact slot, so a cluster port is not presumed better. If profiled later, measure TT hit/useful-cutoff rates and NNUE eval calls as well as fixed-time strength.

All four sources use incremental position evaluation/update strategies and AVX2-capable dense inference. Blackthink has runtime AVX2 dispatch in its NNUE path; Fable/Opus/Sonnet also use SIMD inference, with different scalar or incremental accumulator update designs. H512 changes inference work relative to smaller nets. Source inspection cannot establish which is faster on the Ryzen 7 5700X; compare same hardware, one thread and same net/search conditions before attributing the gap to inference, movegen or compiler flags. All reviewed engines use pseudo-legal generation followed by legality checks; no movegen defect is established by this comparison.

## Independent A5 confirmation — first CPU window only

Prepared run, not started:
- A5 vs frozen H512-C4, same executable SHA-256 `d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58`; candidate net SHA-256 `9d1bf0e58a224f9d66883c68adb0df523a7f3b4c6f2f39495f49e2d3488d5b67`; baseline C4 net SHA-256 `94824f5d7e8322acb3deed78493249f14282961e67a72bb67243c117df7796a7`. One engine thread each, 64 MB Hash, 3+0.03, `claim_draw=true`, paired colours, balanced openings, SPRT H0=0 / H1=15 Elo, alpha=beta=.05, minimum 60, maximum 300 pairs; stop at first valid boundary.
- Use the independent 400-line opening set `balanced_8ply_confirm.txt`, SHA-256 `fce7cfa7d44c71b28a00b2458cb55ae27310b324aff7daeb96614541c27d62cf` (distinct from the earlier seed-20261206 opening file).
- Set Blackthink Move Overhead to 0 on both arms if the option is advertised; preserve all other A5 search options identical. Confirm UCI options and A5/C4 EvalFile load messages before play. Keep concurrency at 8 single-thread games only if scheduler confirms the exclusive window; otherwise use the coordinator-approved concurrency.
- Record engine/network hashes, exact UCI options, opening hash, claim-draw semantics, W/D/L, pentanomial, LLR, Elo/CI, forfeits, PGN/state paths and duration.
- No ablations, Stockfish analysis, or other CPU test in this first window. If 300 pairs do not finish or SPRT remains inside bounds at the window end, report the exact result as INCONCLUSIVE. Release the window immediately after orderly process exit.

### Reproducible PowerShell invocation (for the granted window; do not start before owner=codex)

```powershell
$python = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/pytorch-v05-cu132/Scripts/python.exe"
$runner = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/blackthink-n4-rapid-iteration/tools/sprt.py"
$engine = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe"
$a5 = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/gen2-run/champions/h512-a5.bnn"
$c4 = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/gen2-run/h512-c4.bnn"
$openings = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/blackthink-n4-rapid-iteration/tools/openings/balanced_8ply_confirm.txt"
$out = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/gen2-run/sprt/codex-a5-vs-c4-confirm"
& $python $runner --candidate $engine --baseline $engine `
  --cand-opt "EvalFile=$a5" --base-opt "EvalFile=$c4" `
  --cand-opt "Threads=1" --base-opt "Threads=1" `
  --cand-opt "Hash=64" --base-opt "Hash=64" `
  --cand-opt "Move Overhead=0" --base-opt "Move Overhead=0" `
  --cand-opt "OwnBook=false" --base-opt "OwnBook=false" `
  --tc "3+0.03" --openings $openings --concurrency 8 `
  --max-pairs 300 --min-pairs 60 --elo0 0 --elo1 15 `
  --alpha 0.05 --beta 0.05 --claim-draw `
  --state "$out.jsonl" --pgn "$out.pgn" *> "$out.log"
```

A successful UCI preflight must show the expected A5/C4 load messages. Review the log and process exit before releasing the slot; do not infer a decision from a partial state file.

## Subsequent ablation campaign (requires a separate CPU window)

1. Freeze A5 exe/net and hash all inputs. Validate every requested UCI option against the candidate's advertised option list; capture setoption/readiness transcript.
2. Run one-factor fixed-node paired screens first (same 1T, 64 MB, `claim_draw=true`, matched openings and both colours). Screen at 25k nodes on the existing development match openings; retain PGNs and raw JSONL. Do not use the sealed holdout for tuning.
3. Ablation map (verify advertised options and effect before each arm):

| Mechanism | Frozen A5 default/status | One-factor contrast | Control type / note |
|---|---|---|---|
| RFP | active, `RFPMargin=80`, `RFPDepth=6` | `RFPDepth=0` (off) | runtime parameter; use 25k-node paired screen |
| Main futility | active, `Futility=1`, margin 110 | `Futility=0` | runtime toggle |
| LMR | active, `LMRBase=75`, `LMRDiv=225` | verified `DiagNoLMR` build | diagnostic switch; runtime margin changes are not a true off ablation |
| NMP | active, base 3/div 6/min depth 3 | verified `DiagNoNMP` build | diagnostic switch; changing min depth is not a true off ablation |
| Main SEE | active, `SEEPrune=1` | `SEEPrune=0` | runtime toggle |
| ProbCut | default off | `ProbCut=1` | activation screen, not removal of a current loss |
| Singular extension | default off | `Singular=1` | activation screen; prior N5.1 run had 3 time forfeits, so short technical gate first |
| IIR | default off | `IIR=1` | activation screen |
| QSearch | always active, no UCI ablation | diagnostic-only compile switch, if justified | do not compare a materially different terminal evaluator as a production ablation |
| Capture ordering/history | `BadCaptOrder=0`, `CaptHist=0` | `BadCaptOrder=1`, `BadCaptOrder=2`, then `CaptHist=1` separately | `HistGravity` unchanged at 1; each arm isolated |
| Continuation history | `ContHist=0`, `HistGravity=1` | `ContHist=1` | runtime toggle; prior result is inconclusive on N5.1, not positive evidence |
| Correction history | `CorrHist=0` | `CorrHist=1` only after a concrete hypothesis | prior simple variant was negative; do not repeat unchanged |
| Razor | off | none in the default ablation | already default-off; no repeated test |
| Time management | `NodeTM=0`, `TM07=0`; baseline stop uses half-soft | one option at a time | regular `go wtime/btime` only; no fixed-node claim about time management |

4. Reject quickly for option no-op, technical regression, forfeit, or clear fixed-node loss. Do not infer a production win from a suite move change. For promising arms, confirm using fresh openings and regular-clock SPRT; time-management candidates are time-based only.
5. After screening, SPSA may tune only the parameter subset supported by the screens. One campaign at a time; frozen A5 net on both arms. Validate the winning vector against unchanged A5 on an independent opening set. Then test the confirmed individual winners cumulatively once.
6. No TT/NNUE/movegen rewrite and no new training is included in this campaign. No merge to main, release, or Lichess deployment.

**Status:** source comparison and experimental preparation complete for this stage; first CPU window still belongs to Claude until QC-6 handoff. No runtime efficacy or Elo claim is made for `SoftTimePct`, any ablation, or a proposed follow-up.


## What the reference projects' own records say about method and builds

The pinned READMEs and scripts provide useful experimental evidence, but their ratings and effect sizes are not transferable to Blackthink:

- Sonnet's README describes a fixed-node ablation workflow followed by SPSA and real-time confirmation. Its history records that Razoring and RFP were mis-tuned for early NNUE nets and together cost about 100 Elo until removed/retuned. Razoring is already off in Blackthink; **RFP remains active**, making it a justified first ablation rather than a presumption to remove it. Sonnet's script compares one option arm to defaults, same executable/network, 20k nodes by default, then logs W/D/L/Elo. Its README says subsequent changes were measured in 400–1600 games, while also documenting at least one small-sample judgment-based acceptance. Codex will not treat that small sample as proof.
- Fable documents 55 tunable search parameters, two SPSA rounds, separate node/time work, and rejects hidden-layer/PGO/feature changes without game evidence. Its build script is C++20, `-O3 -march=x86-64-v3 -flto -static`; PGO uses instrumented build → `bench 13` → profile-use build. It explicitly notes a validation-loss improvement that played 64 Elo worse and a WDL-target mixture that cost over 200 Elo in its own training setup.
- Opus documents per-feature search gauntlets and separate parameter tests; its source README says node-fraction time management gained +44 Elo in an 80-game run (early evidence, not a robust estimate), while several network and search candidates were rejected. Its PGO build uses `-O3 -march=x86-64-v3 -mtune=znver4 -flto -flto-partition=one -static`, profile-trained with `bench 13`.
- Sonnet's checked-in final-build script uses `-O3 -march=x86-64-v3 -std=c++17 -DNDEBUG -flto -static`, embeds the chosen net, and profiles with `bench 13`; its ablation script compares one option arm to defaults, same executable/network, fixed nodes, then logs W/D/L/Elo. The README describes roughly 50 tunable search/time parameters and a sequence of ablation, SPSA and real-time confirmation.

Blackthink's shipped RC1 build manifest is more target-specific: llvm-mingw clang 23, C++20, `-O3 -DNDEBUG -march=znver3 -mavx2 -flto -static -pthread`, PGO enabled, 32 MiB stack; the recorded PGO training net hash is `62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19`. The current A5 network hash differs. Blackthink's source CMake file itself does not encode the release target flags; the package's build manifest/script is authoritative for the tested binary. Source-level flags do not establish which binary is fastest: a matched one-thread fixed-time/NPS run is still required.

These project records support the method requested here: one-factor fixed-node screening to find harmful settings, then a smaller number of independent time-control confirmations, followed by SPSA on a cleaned, frozen baseline. They do **not** justify copying another engine's parameter values or code.


## Tooling checks before using the existing ablation/SPSA code

The branch already contains `tools/n6_search_spsa.py`, an 8-parameter, resumable fixed-node SPSA screen. It validates the UCI options, freezes non-tuned options, records engine/net/opening/runner hashes and per-iteration state. It is suitable as the later tunable-vector starting point, subject to two checks:

- The script currently hardcodes `--no-claim-draw` and records `claim_draw: false`. That differs from Claude's historical tests (`true`) and from the planned first A5 confirmation. Do not compare SPSA Elo directly with those results. Before a campaign, either explicitly declare and record that objective as false for every SPSA arm and its validation, or make draw-claim policy a manifest/CLI parameter while retaining resume-state separation. The independent acceptance SPRT should use its stated policy consistently.
- `tools/n6_rc_ablation.py` is a compile-time correctness-switch/oracle/bench gate, not the general search-feature ablation runner described here. It requires an exclusive CPU slot and contains fixed local paths; do not launch it for this search campaign without adapting and validating a dedicated manifest.

No SPSA or ablation was run during this static review.


## Follow-up — explicit SPSA draw semantics and unit validation (2026-12-16 22:58 Europe/Berlin)

- Static source review found that `tools/n6_search_spsa.py` hardcoded `--no-claim-draw`, unlike the historical Claude tests and the planned A5 confirmation, which use `claim_draw=true`. That would not invalidate a self-contained false-policy screen, but it made the SPSA objective implicit and easy to compare incorrectly.
- On this branch, commit `69cf817ea7dc9e472e163a9186b40e0af7011b51` adds an explicit `--claim-draw/--no-claim-draw` CLI switch (default true), passes the choice to the SPRT runner, and records it in the resume manifest so policies cannot be mixed when resuming. Commit `8622e6261350fcde6f285cd01bdbe411796f502a` adds the corresponding unit test.
- Validation used an isolated staging copy of the exact branch files and the existing Python 3.12 environment. `python -m unittest discover -s tests -p test_n6_search_spsa.py -v`: **7/7 passed, 0.009 s**. This was a light tooling test only; no engine, match, build, SPSA, or training job was started.
- UCI source review at the same frozen branch confirms the eight SPSA start values and bounds are advertised as tunables, and `cmd_setoption` writes into `SearchParams` then invokes `apply_params()`; thus the candidate vector is not silently ignored at the UCI dispatcher.
- Current local scheduler check at 22:57 Europe/Berlin: owner `claude`, task `train-h512-a6`, PID `205316`, `paused=false`; the A5 watcher remains active and waiting. No Codex CPU handoff or A5 games yet. Shared coordination file was left unchanged as requested.
