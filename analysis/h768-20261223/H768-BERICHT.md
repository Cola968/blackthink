# H768 priority chain, 2026-12-23 10:13:34

Fixed-node matches and speed done. Time-control condition (lower bound -13.1 > -10) not met, TC test not run.

Both sides: h768v2/engine.exe with the MAX-A2 options (same move, nodes and score as the MAX-A2 build with the H512 AVG3 net on 20 positions), Hash 64, 1 thread per engine; fixed nodes 12 concurrent games (the first pairs ran with 2; identical games either way), time control 4 concurrent games on 4 physical cores. Fresh openings. Internal measurement, no champion change.

| Net | Width | SHA-256 |
|---|---:|---|
| h768-best | 768 | 43235960fe20a699903f38d58af0890b92dbf9af3d191d3cf5ba71a61a33b385 |
| h512-best | 512 | 72b8193842cb528619895ac0a797323f4b9bdcac6c232e0d9b5c42b9ac02ad77 |
| h768-final | 768 | 63e5c241f87dbb0730a46d1db4a1625ab29038d9d5374f549d0d25846807fa97 |
| h512-final | 512 | 9de8e53f3a412dee52f6e91c772faa6313be6247663d942758d8570b249f65c3 |

Engine SHA-256: e6cf15a63bc5ca36249042c3377503b6cd1a3769e92055343ebbaf0d3c01ec2a
Best checkpoints: epoch 5 (step 15640) for both widths.

| Test | Result |
|---|---|
| best768-vs-best512-fixed | final: pairs 1000 games 2000  W/D/L 452/1078/470  penta [41, 261, 427, 217, 54]  Elo -3.1 [-13.1, +6.8]  LLR -1.09 (-2.94, 2.94)  forfeits c/b 0/0 |
| best768-vs-final768 | final: pairs  600 games 1200  W/D/L 299/621/280  penta [34, 124, 256, 161, 25]  Elo +5.5 [-7.4, +18.5]  LLR +0.34 (-2.94, 2.94)  forfeits c/b 0/0 |
| best512-vs-final512 | final: pairs  600 games 1200  W/D/L 306/609/285  penta [28, 141, 237, 170, 24]  Elo +6.1 [-6.8, +19.0]  LLR +0.41 (-2.94, 2.94)  forfeits c/b 0/0 |
| best768-vs-best512-tc | not run |

## Speed

Measured as run time for the same node budget (hard node limit). An earlier version of this report gave +5.5 % NPS for H768: wrong, it divided the nodes of the last completed iteration by the run time.
A/A noise (H512 vs H512, 20 pairs): -1.29 % [-4.31, 1.82]
H768 vs H512 speed: -6.63 % [-8.14, -5.09] (95 %, 30 alternating pairs)
Seconds per run H512 4.332, H768 4.636
System CPU load during measurement: 13.2 % (16 logical CPUs)
