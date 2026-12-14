# N6 H512 25M acceptance — Codex status

Snapshot: 2026-12-14 07:37 Europe/Berlin  
Branch: `codex/n6-h512-25m-acceptance`  
Mode: preparation only; no engine build, suite run, SPRT, benchmark, or training started by Codex.

## Handoff and resource gate

Claude's existing status report on `claude/n51-night` was updated 07:23:45 local. It reports 7,088 completed 64-game chunks, C: 20.4 GiB free, RTX 4070 at 94% utilization / 2,817 MiB / 61.02 °C, and H512 training metrics at step 1,200. Datagen output had reached 32,629,340 train rows and 3,643,857 validation rows at about 762.4 raw train rows/s. This confirms downstream training has started, but is not a final handoff.

No H512-25M handoff manifest or explicit exclusive CPU release has been provided to Codex. The frozen H512 acceptance plan therefore blocks all CPU-intensive acceptance tasks. No SPRT, engine search suite, feature test, or datagen speed benchmark has been started. GPU training remains Claude's.

A quick local process snapshot showed two newly started bash processes, 16 `bt_selfplay` processes were not re-counted in this snapshot, and Windows process command-line access remains restricted. Do not infer direct process ownership from names alone or terminate any process.

## Prepared acceptance sequence

After a timestamped Claude handoff and exclusive CPU release:

1. Verify handed-off engine/network/report/config hashes, training provenance, CUDA device, and exact independent-holdout exclusion evidence.
2. Run production-engine NNUE parity for the handed-off H512 net.
3. Score the frozen 504-position suite and verified independent holdout at both 25k nodes and 12 ms; one thread, same effective UCI settings, separate output files.
4. Apply the existing gross-miss judge and report fixed/new/remaining errors and per-category counts, with legal bestmove/PV checks and median NPS.
5. If all technical gates pass, compare directly against the frozen N5.1 reference under paired, identical time conditions. An undecided test is INCONCLUSIVE.
6. Only after network acceptance, evaluate Correction History, Singular Extensions, and Continuation History individually as specified in the acceptance plan. Datagen throughput benchmarks come after these tests and only if CPU capacity is explicitly free.

No quality gate is waived. No claim is made that the 8/504 target or noninferiority has passed.

## Next action

Wait for the final 25M artifact manifest, Q3/parity/holdout evidence, and explicit CPU release. Continue preparation only. No extra monitor was started; Claude's existing GitHub monitor remains the status source.
