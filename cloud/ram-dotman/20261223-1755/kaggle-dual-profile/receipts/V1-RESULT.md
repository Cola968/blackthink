# Private T4 x2 diagnostic matched profile — 2026-12-23
Kaggle private version ID 387033087 ([result](https://www.kaggle.com/code/maxsedel/blackthink-private-dual-t4-profiling?scriptVersionId=387033087)), successful 96.5 s, internal PROFILE_DONE COMPLETE in 77.845897 s. Original approved 600-game pilot (11,644 train/1,515 validation); training-format workload only, no validation, checkpoint, weight exports, or Champion comparisons. Script SHA 6ccbd5087cd0d54e03bd5fe491465f81de10c1ac21ef64e16ecd2bd6b629c5df; notebook SHA 0952730ce4b9680843fd6e179c9b05a0fec8e3871ebc71dcc6e6dec86b484bad. PyTorch 2.11.0+cu130, Tesla T4 x2, four logical CPUs in affinity. Transcribed from visible aggregate notebook output, no raw file hash claimed.
| Batch | mode | threads / process | total samples | joint s | measured positions/s |
|---:|---|---:|---:|---:|---:|
| 1024 | solo 0 |1|131072|1.21627|107765.78 |
| 1024 | solo 1 |1|131072|1.19571|109618.79 |
| 1024 | dual |1|262144|1.22041|214800.49 |
| 1024 | dual |4|262144|1.22250|214432.16 |
| 4096 | solo 0 |1|131072|0.63323|206988.84 |
| 4096 | dual |1|262144|0.65468|400416.17 |
| 8192 | solo 0 |1|196608|0.79910|246035.81 |
| 8192 | dual |1|393216|0.80546|488188.16 |
| 4096 | dual, predecoded |1|262144|0.62284|420885.03 |
| 4096 | dual, split CPU affinity |1|262144|0.65892|397836.81 |

All ten cases finite and OK; direct H512 A3 QAT decode/forward/backward/AdamW/clip, no disk I/O or validation inside timed segment; warmups excluded. Repeated pilot rows, count is position *processings*, not unique positions; matched batch 8192 dual/solo 1.9842x (+98.42%); 4096 1.9345x; 1024 dual vs mean solo 1.9762x. Earlier end-to-end/initial measurement only +9.4%; this isolates actual computational throughput. CPU equivalent utilization ~2 cores dual, 1 vs4 torch thread setting negligible; largest batches reserved 492.8 MB peak per GPU (305.4 MB allocated), no peak observed VRAM bottleneck. 4096 cached decode ~5.11% throughput gain, CUDA decode phase ~2.0 ms to ~0.16 ms, cache setup ~0.235 s; pilot-only full cache; larger packs need memory/split correctness checks. 8192 direct forward/backward QAT ~30 ms; sparse periodic utilization sampling (some dual short cases no samples), cannot infer average occupancy or power.
Timing segments ~0.6–1.2 s, no confidence intervals, no actual full training/I/O/validation checkpoint overhead; don't change batch or learning rate solely based on throughput (optimization updates differ). Use identical matched hyperparameters; one CPU torch thread per process and dual independent arms plausible. Profile demonstrates near-2x *steady-state* scaling rather than guaranteeing exact production throughput.
After refresh Kaggle UI shows 00:05/30h total used, ~29h55 min remaining, no payment or additional plan. Display delta 00:03→00:05 after 96.5s run consistent with elapsed-session accounting rounding, not proof of multi-GPU billing rule. No paid resources. 
