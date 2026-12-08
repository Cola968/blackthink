# N3 morning report

Written 2026-12-08 22:59:57Z by `tools/n3_overnight.sh` (step markers in `/home/user/nnue-data/n3/overnight.state`).

## Status
- finished steps: none
- failure: none recorded

## 1. Generation
```
[103540/190000, 451.3 games/min, 25 python fallbacks]
[103560/190000, 451.2 games/min, 25 python fallbacks]
[103580/190000, 451.2 games/min, 25 python fallbacks]
```

## 2. Data check (new pack, N2 teacher)
- not run
- pack QC (D1-D6): not run
- mix QC (D1-D6): not run

## 3. Training (CPU, base recipe = N2's: warm start, QAT, H128, lr 1e-4 cosine, wd 0.1, batch 16384, lambda 0, seed 2; NOT ablated)
- no training metrics

## 4. N3 vs N2 (same binary, EvalFile differs; SPRT H0 0 / H1 +10, alpha=beta=0.05; Elo = relative, 95 % CI)

| test | verdict | Elo [95 % CI] | pairs | last line |
|---|---|---|---|---|
| N3_vs_N2_nodes5000 | not run | | | |
| N3_vs_N2_3p0.03 | not run | | | |
| N3_vs_N2_10p0.1 | not run | | | |
| N3_vs_N2_nodes2000 | not run | | | |
| N3_vs_N2_3p0.03_confirmset | not run | | | |
| N3_vs_seeq_3p0.03 | not run | | | |

N3 counts as better only if 3+0.03 and 10+0.1 both accept H1 (or lower bound > 0 at >= 100 pairs) and fixed-node is not negative (N3-PLAN section 6). Nothing is adopted automatically.

## 5. Files
- data: `/home/user/nnue-data/n3/data/N3` (raw games), `/home/user/nnue-data/n3/set` (export), `/home/user/nnue-data/n3/pack`, `/home/user/nnue-data/n3/mix` (training pack)
- training run: `/home/user/nnue-data/n3/train/N3-base` (checkpoint.pt, best.pt, metrics.jsonl); net `/home/user/nnue-data/n3/N3-base.bnn`
- logs: `/home/user/nnue-data/n3/overnight.log`, `/home/user/nnue-data/n3/results`
- branch `n3-overnight-results`: report, script, small logs/configs only

## 6. Recommendation
- Pipeline did not reach the games yet; see status.
