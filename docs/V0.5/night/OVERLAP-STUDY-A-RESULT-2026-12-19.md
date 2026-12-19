# Overlap study (real selfplay + GPU training)

| scenario | workers | start-up s | games/h (steady) | positions/h | train steps/s | GPU % / W / C max | SM clock mean/min | throttle samples |
|---|---|---|---|---|---|---|---|---|
| train-alone | 0 | n/a | n/a | n/a | 30.853 | 92.6 / 116.3 / 73.58 | 2814.4 / 2805.0 | 24 |
| sp8-alone | 8 | 10.0 | 153,986 | 9,965,750 | n/a | 1.1 / 7.0 / 57.09 | 225.6 / 210.0 | 24 |
| sp12-alone | 12 | 6.0 | 200,539 | 13,017,561 | n/a | 1.0 / 5.4 / 45.64 | 210.0 / 210.0 | 24 |
| sp16-alone | 16 | 6.0 | 213,060 | 13,734,635 | n/a | 1.0 / 5.1 / 41.79 | 210.0 / 210.0 | 24 |
| sp6+train | 6 | 10.0 | 121,062 | 7,860,695 | 29.255 | 87.1 / 112.7 / 73.0 | 2811.9 / 2805.0 | 24 |
| sp7+train | 7 | 9.0 | 134,222 | 8,689,163 | 28.998 | 86.9 / 119.4 / 77.41 | 2805.0 / 2805.0 | 24 |
| sp8+train | 8 | 8.0 | 143,202 | 9,267,723 | 28.52 | 85.2 / 117.8 / 77.31 | 2805.0 / 2805.0 | 24 |

## Combined throughput vs serial time-sharing (index 1.00 = serial; positions/h relative to the best selfplay-alone setting, steps/s relative to training alone)

| scenario | selfplay rel. | training rel. | combined index | gain vs serial |
|---|---|---|---|---|
| sp6+train | 0.57 | 0.95 | 1.52 | +52 % |
| sp7+train | 0.63 | 0.94 | 1.57 | +57 % |
| sp8+train | 0.67 | 0.92 | 1.60 | +60 % |

Index = selfplay_rel + training_rel: serial execution gives exactly 1.00 (each job gets half the time at full rate, best serial selfplay setting = highest positions/h of 8/12/16 workers alone). Valid only while both jobs always have work.

## Reproducibility of fixed-node games under parallel load

```
{
 "games": 24,
 "idle1_eq_idle2": true,
 "idle_eq_load1": true,
 "idle_eq_load2": true,
 "note": "identical sorted move lists of all games = fixed-node results are reproducible under parallel load"
}
```
