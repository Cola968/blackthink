# GPU quiet-night training measurements (RTX 4070, Gen14 Mirror run, 2026-12-20) - for later comparison
Settings were changed by the owner manually (admin PowerShell); Claude changed nothing. Workload: Gen14 Mirror H512 QAT, batch 16384, 3460 steps/epoch = 56.7 M samples/epoch (batch x steps).
Epoch wall time from checkpoint file timestamps (epoch-XX.pt mtime, measured):
| epoch | end | seconds | state (owner log, mapping by time = approximate) |
|---|---|---|---|
| 1-5 | 21:56:57..22:04:45 | 116,118,118,118 (ep1 ~123) | original: 2775 MHz, 118.6 W, 77 C, fan 73 % |
| 6 | 22:06:56 | 131 | transition (100 W limit: 99 W, 70 C, fan 67 %) |
| 7 | 22:09:15 | 139 | 1800 MHz: ~69 W, 62 C, fan 45 % |
| 8 | 22:11:37 | 142 | 1800 -> 1710 MHz transition |
| 9+ | - | pending | 1710 MHz, 100 W limit: measured 22:12: 67.4-67.7 W, 61.9-62.4 C, fan 42 %, util 95 % |
Throughput (samples/s): original 56.7M/117 s = 485k/s; ep7 408k/s (-16 %); ep8 399k/s (-18 %).
Energy efficiency (samples per Ws, GPU power only, uses mean epoch time of the state; ESTIMATES because power was sampled, not integrated): original 56.7M/(118.6*117) = 4,090; 99 W limit ~ 56.7M/(99*131) = 4,370; 1800 MHz 56.7M/(69*139) = 5,910; 1710 MHz 56.7M/(67.5*~143 [extrapolated]) ~ 5,870.
Conclusion so far (measured + extrapolated): ~ -18 % throughput for ~ -43 % power, ~ +43 % samples/Ws, fan 73 -> 42 %. 1800 -> 1710 MHz gains no efficiency (flat) but costs time: next sample points needed (e.g. 1500/1900 MHz).
