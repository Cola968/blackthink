# Resource plan, 31.12.2026 12:20 (no money spent, nothing rented; budget 0 EUR)

## Measured
- 2,000 games at 5+0.05 on 12 threads: 42 min, uncertainty +-8.6 Elo. 800 games at 20+0.2: about 68 min, +-12. External, 1,200 games per side at 10+0.1: 114 min.
- Released CPU time by day 09:20-22:00: 12.7 h, about 18 matches of 2,000 games if nothing else runs.
- G4 net training: 9,700 steps, four arms before 10:00. Teacher pilots 10-22 min each, graph and transformer hours.

## Consequence (calculated)
- To see an effect of +5 Elo at all, about 6,000 games are needed (+-5), so 2.1 h. One PC: about 6 hypotheses per day and nothing else. 24 hypotheses: 4 days. A second machine of the same speed halves this.
- The bottleneck is the CPU, not the graphics card.

## Who does what
| Machine | Work |
|---|---|
| own CPU, day | timed matches only: G4/G5, then external comparisons |
| own CPU, night (released nights, 5 workers) | training data |
| RTX 4070, day | net training first, teachers after it |
| Ram, existing free cloud | reference set, label counts, independent review |
| additional CPU server, only if approved | fixed-node pre-tests, new search of the t rows, extra data. Never timed matches mixed with this PC's results |

## Pipeline
1. Fixed-node pre-test 2,000 games: stop anything below 0. 2. Timed SPRT [0, 5] at 5+0.05. 3. 800 games at 20+0.2. 4. External. Every stage new openings; count how many ideas were tried.
Order: OP3700-EXPERIMENTE.md. At most two ideas of the same class at once.

## Server: recommendation
Decide after the external G4 result. It is worth it if G4 also gains externally: then more data and more tests have a proven use. If not, more computing time would only speed up work on the wrong measure. Current prices were not checked; before any booking: price, runtime limit, data protection terms, owner's yes.
