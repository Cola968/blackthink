# N6: shared-network parallel labels and exact PGO build

Parent `chatgpt/n6-staged-datagen` @ `4c73e63c1e28bd469b12bca33b06b065d8054196`.
Separate experimental branch. No production PC changes, no release, no teacher change or reduction of node budgets.

## Native parallel labeler

`label-parallel NET NODES HASH fresh|fresh-sparse WORKERS` reads one finite block of up to 10,000 sorted ID/FEN jobs and delivers the same ordered 5-column TSV as label-batch. 1–16 threads; all search instances, TT, accumulator stacks and histories are private. The validated immutable weights are loaded once and shared. Dynamic atomic next-index avoids static slow-worker tails. Memory cap on aggregate TT 4096 MiB. No retain mode: a new workload order with retained history changes labels, so use the existing retain path unchanged. Entire input is parsed before execution, and failed/invalid blocks never publish result rows. Joining workers before result output, exact count validation and existing immutable receipts protect resume. No shared SMP search TT.

`n6_label_blocks.py --workers 1 --native-workers 12 --block 5000` activates the mode on a **new** direct fresh campaign. The old process mode remains available, and scheduling/worker count can change at block boundaries with the same pinned binary/net/input/node/hash/policy. Never switch the binary or hash policy in an active campaign.

## Measurement (Linux sandbox)

Actual trained archived A1 H512: 64 generated FENs, 2/4/8/12/16 threads, fresh and fresh-sparse, 640 exact comparisons of full output (including node count). Invalid input and duplicate ID rejection. Native resume 16 -> 24 rows, first block immutable, only missing block computed.

Synthetic BT-A2 H768: 240 own/generated FENs, 40k/fresh/16 MiB per worker, alternating process/thread configurations twice, all 2,880 output rows equal to the single-worker reference. These are engineering fixtures, NOT production N6 weights. Median measured rates:

| Workers | Separate processes | Shared network threads | Ratio |
|---:|---:|---:|---:|
| 2 | 57.46/s | 59.12/s | 1.029 |
| 4 | 104.53/s | 112.81/s | 1.079 |
| 8 | 188.52/s | 206.98/s | 1.098 |

Actual Ryzen 5700X rates unknown; benchmark 4/8/12/16 workers with the actual N6 net. Shared NNUE weights may especially help larger nets; no guaranteed gain on every host.

`n6_label_tune.py` runs the same jobs with each configuration in alternating order, rejects result differences and outputs the fastest measured execution (no auto deployment). `--tune-report` on block runner chooses that execution only for identical input, engine, NNUE, node limit, hash and policy fingerprints. The 16-row/4k smoke with a matching report selected the measured mode and emitted a valid immutable prefix. Reports do not authorize deployment.

```
python tools/n6_label_tune.py --engine ENGINE --net NET --input stage.tsv --out tuning.json --workers 4 8 12 16 --rows 1000 --exclusive-cpu-confirmed
python tools/n6_label_blocks.py --engine ENGINE --net NET --input stage.tsv --out labels/stage-00 --block 5000 --tune-report tuning.json --execute --exclusive-cpu-confirmed
```

## GCC PGO build (owner host: znver3)

`n6_pgo_build.py` builds baseline, LTO, and instrumented plus optimized PGO from the pinned C++ source using identical architecture/optimization baseline. Profile on own/generated, non-holdout training positions, verify on disjoint FENs. Fails if counters absent or GCC profile coverage mismatch; all outputs compared exactly before selecting a candidate. Windows MinGW link uses a 32 MiB stack reserve consistently. New directory only; no overwritten production executable. Use only on idle CPU. Benchmark generated on parent source (before new native-thread main), GCC 14.2, x86-64-v3, archived A1 H512: 300 profile FENs, disjoint 120 verify FENs. 40k nodes, 16 MiB. 1,920 exact full output comparisons across two policies and two build variants.

| Build | Fresh speed ratio | Retain speed ratio |
|---|---:|---:|
| O3 + LTO | 0.949x | 0.947x |
| O3 + LTO + PGO | 1.067x | 1.023x |

Short timing and different CPU; no production guarantee or combined gain claim. LTO alone lost on this sample. Actual native-thread + PGO must be measured together with actual N6 teacher on Ryzen; do not add/multiply historical speed percentages. This is GCC/MinGW, not MSVC build automation; test native linker/correctness on Windows.

```
python tools/n6_pgo_build.py --src src --net NET --profile own-profile.tsv --verify disjoint-check.tsv --out build/n6-pgo --arch znver3 --exclusive-cpu-confirmed --own-profile-confirmed
```
Example job file: original ascending ID TAB full FEN. Compare candidates with ordinary same-source O3 build for actual 40k throughput and game quality. No release without existing correctness, time-SPRT and blunder gates.

## Realistic total wall time

25M x 40k = 1 trillion searched nodes. At 500 labels/s the arithmetic lower bound for that measured throughput is 13.89 hours, excluding all non-search work. If the owner host independently confirms +10% throughput, that would be 12.63h, not a 10x speedup. Use incremental 2.5M stages and existing 2.25M native labels instead of waiting for all 25M before training; use only the completed IDs in the pack. Adaptive search remains quarantined after failed quality gate. Do not promise larger gains without measurement.
