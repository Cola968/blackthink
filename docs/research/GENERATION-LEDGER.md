# Generation ledger (reconstructed, read-only)

Generated 2026-12-19 17:44 from `auto/state.json`, `auto/auto.log`, `sprt/*.log`. Orchestrator generations 5-12 only (earlier N5.1 / H512-25M / C4 steps are not in this state file).

**Reading rules.** Elo values come from *different tests and references* (fixed-node 25k-node SPRT vs the then-champion; time-based 3+0.03 only where it was run). They are never summed or chained. "wall" = wall-clock including pauses/quiet phases (not pure compute); "train" and "SPRT wall" are measured stage times. An H0 reject after the fixed-node test has no time-based test.

| gen | candidate | real reference (fixed / STC) | train rows | selfplay | recipe | fixed-node Elo [95 % CI] | SPRT fixed | time-based Elo 3+0.03 [CI] | SPRT STC | outcome | status | train h | SPRT-fixed h | selfplay wall h | gen active compute h | gen wall-clock h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 | h512-a6 | h512-a5 / h512-a5 | 11309732 | 200000x2500 | p16, λ0.25, 12 ep, lr 0.0003, pool 1 | +65.9 [+33.0, +100.0] (n=112) | H1 | +81.0 [+45.3, +118.4] (n=83) | H1 | PROMOTED-FULL | full | 0.17 | 0.02 | 1.35 | 2.16 | 13.31 |
| 6 | h512-a6w | h512-a6 / - | 11309732 | 200000x2500 | champion, λ0.25, 12 ep, lr 0.0003, pool 1 | -2.9 [-17.8, +12.0] (n=540) | H0 | n/a | - | H0 | - | 0.17 | 0.10 | 1.35 | 2.16 | 13.31 |
| 6 | h512-a6f | h512-a6 / h512-a6 | 11309732 | 200000x2500 | p16, λ0.0, 12 ep, lr 0.0003, pool 1 | +70.1 [+35.3, +106.3] (n=108) | H1 | +54.2 [+25.5, +83.6] (n=139) | H1 | PROMOTED-FULL | full | 0.17 | 0.02 | 1.35 | 2.16 | 13.31 |
| 7 | h512-a7 | h512-a6f / - | 11427182 | 200000x2500 | p16, λ0.25, 12 ep, lr 0.0003, pool 1 | -47.5 [-77.9, -17.9] (n=114) | H0 | n/a | - | H0 | - | 0.15 | 0.02 | 1.33 | 1.95 | 2.19 |
| 7 | h512-a7w | h512-a6f / - | 11427182 | 200000x2500 | champion, λ0.25, 12 ep, lr 0.0003, pool 1 | -32.2 [-58.2, -6.7] (n=200) | H0 | n/a | - | H0 | - | 0.15 | 0.04 | 1.33 | 1.95 | 2.19 |
| 7 | h512-a7f | h512-a6f / - | 11427182 | 200000x2500 | p16, λ0.0, 12 ep, lr 0.0003, pool 1 | -4.4 [-19.6, +10.9] (n=555) | H0 | n/a | - | H0 | - | 0.15 | 0.11 | 1.33 | 1.95 | 2.19 |
| 8 | h512-a8 | h512-a6f / h512-a6f | 11460061 | 200000x2500 | p16, λ0.25, 20 ep, lr 0.0002, pool 4 | +24.1 [+6.3, +42.1] (n=382) | H1 | +1.2 [-17.9, +20.2] (n=300) | INCONCLUSIVE | PROMOTED-PROVISIONAL | provisional | 0.53 | 0.08 | 1.31 | 3.42 | 4.41 |
| 8 | h512-a8w | h512-a8 / - | 11460061 | 200000x2500 | champion, λ0.25, 20 ep, lr 0.0002, pool 4 | -27.0 [-52.9, -1.3] (n=200) | H0 | n/a | - | H0 | - | 0.57 | 0.04 | 1.31 | 3.42 | 4.41 |
| 8 | h512-a8f | h512-a8 / h512-a8 | 11460061 | 200000x2500 | p16, λ0.0, 20 ep, lr 0.0002, pool 4 | +78.0 [+46.7, +110.5] (n=111) | H1 | +41.4 [+15.9, +67.4] (n=118) | H1 | PROMOTED-FULL | full | 0.60 | 0.02 | 1.31 | 3.42 | 4.41 |
| 9 | h512-a9 | h512-a8f / - | 3145834 | 50000x10000 | p16, λ0.25, 12 ep, lr 0.0003, pool 1 | -124.6 [-160.6, -91.0] (n=109) | H0 | n/a | - | H0 | - | 0.10 | 0.02 | 4.33 | 4.69 | 24.11 |
| 9 | h512-a9w | h512-a8f / - | 3145834 | 50000x10000 | champion, λ0.25, 12 ep, lr 0.0003, pool 1 | -36.3 [-66.4, -6.7] (n=120) | H0 | n/a | - | H0 | - | 0.10 | 0.03 | 4.33 | 4.69 | 24.11 |
| 9 | h512-a9f | h512-a8f / - | 3145834 | 50000x10000 | p16, λ0.0, 12 ep, lr 0.0003, pool 1 | -63.9 [-94.7, -34.0] (n=110) | H0 | n/a | - | H0 | - | 0.10 | 0.02 | 4.33 | 4.69 | 24.11 |
| 10 | h512-a10 | h512-a8f / - | 11394057 | 200000x2500 | p16, λ0.25, 20 ep, lr 0.0002, pool 4 | -46.6 [-82.0, -12.1] (n=120) | H0 | n/a | - | H0 | - | 0.58 | 0.03 | 1.08 | 3.02 | 3.32 |
| 10 | h512-a10w | h512-a8f / h512-a8f | 11394057 | 200000x2500 | champion, λ0.0, 20 ep, lr 0.0002, pool 4 | +73.5 [+41.3, +106.9] (n=108) | H1 | +22.6 [+4.6, +40.8] (n=300) | INCONCLUSIVE | PROMOTED-PROVISIONAL | provisional | 0.55 | 0.02 | 1.08 | 3.02 | 3.32 |
| 10 | h512-a10f | h512-a10w / - | 11394057 | 200000x2500 | p16, λ0.0, 20 ep, lr 0.0002, pool 4 | -19.0 [-40.2, +2.1] (n=220) | H0 | n/a | - | H0 | - | 0.53 | 0.04 | 1.08 | 3.02 | 3.32 |
| 11 | h512-a11 | h512-a10w / - | 11358151 | 200000x2500 | p16, λ0.25, 16 ep, lr 0.0003, pool 3 | -74.4 [-110.6, -39.8] (n=109) | H0 | n/a | - | H0 | - | 0.33 | 0.02 | 1.31 | 2.70 | 16.46 |
| 11 | h512-a11w | h512-a10w / h512-a10w | 11358151 | 200000x2500 | champion, λ0.0, 16 ep, lr 0.0003, pool 3 | +24.4 [+7.6, +41.3] (n=356) | H1 | +11.0 [-8.0, +30.1] (n=300) | INCONCLUSIVE | PROMOTED-PROVISIONAL | full | 0.35 | 0.11 | 1.31 | 2.70 | 16.46 |
| 11 | h512-a11f | h512-a11w / - | 11358151 | 200000x2500 | p16, λ0.0, 16 ep, lr 0.0003, pool 3 | -24.7 [-48.3, -1.4] (n=190) | H0 | n/a | - | H0 | - | 0.34 | 0.04 | 1.31 | 2.70 | 16.46 |
| 12 | h512-a12c0 | h512-a11w / - | 11306116 | 200000x2500 | champion, λ0.0, 20 ep, lr 0.0002, pool 4 | +37.9 [+15.0, +61.1] (n=207) | H1 | n/a | - | open | - | 0.57 | 0.04 | 3.22 | 3.83 | n/a |

## Per-step gain vs. compute (single steps, same test type only)

| gen | promoted | fixed-node Elo vs ref | generation active compute h | Elo per active compute hour (indicative: one candidate vs the whole generation cost) | confirmation |
|---|---|---|---|---|---|
| 6 | h512-a6 | +65.9 [+33.0, +100.0] vs h512-a5 | 2.16 | +30.6 | full |
| 6 | h512-a6f | +70.1 [+35.3, +106.3] vs h512-a6 | 2.16 | +32.5 | full |
| 8 | h512-a8 | +24.1 [+6.3, +42.1] vs h512-a6f | 3.42 | +7.0 | provisional |
| 8 | h512-a8f | +78.0 [+46.7, +110.5] vs h512-a8 | 3.42 | +22.8 | full |
| 10 | h512-a10w | +73.5 [+41.3, +106.9] vs h512-a8f | 3.02 | +24.3 | provisional |
| 11 | h512-a11w | +24.4 [+7.6, +41.3] vs h512-a10w | 2.70 | +9.1 | full |

## Long-confirmation results recorded by the orchestrator (3+0.03, vs the last "confirmed" champion)

| time | candidate | vs | verdict | Elo [CI] | note |
|---|---|---|---|---|---|
| 2026-12-19 12:33:53 | h512-a11w | h512-a8f | CONFIRMED (H1) | +30.0 [+9.6, +50.6] (n=203) | result of the run at 12:25-12:33 on 2026-12-19; the owner marked the A11W STC test of this period as contaminated (concurrent load) -> NOT accepted as clean confirmation |

Current orchestrator champion label: **h512-a11w** (full). Note: this label is the orchestrator's; see the confirmation review in the status report before treating it as externally confirmed.
