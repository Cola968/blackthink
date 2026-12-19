# Threshold study (separate evaluation, no policy change): 8 engines + GPU training

invalid blocks: [0, 2, 3, 5, 6, 8, 9, 11, 12]. Combined gain = 1 - e - t (fractions) = extra work per unit time of overlapping vs serial execution when both jobs always have work.

| metric | loss % (95 % CI) | train loss % | combined gain % (worst CI) | <5 % | <10 % | <15 % |
|---|---|---|---|---|---|---|
| fixed-node nodes/s (selfplay, fixed-node SPRT) | 9.9 [4.4, 16.2] | 2.2 | +88.0 (+81.7) | above | median below, CI not | median below, CI not |
| TC NPS (informational: TC tests stay exclusive) | 5.1 [0.5, 7.6] | 2.2 | +92.7 (+90.2) | above | below | below |
