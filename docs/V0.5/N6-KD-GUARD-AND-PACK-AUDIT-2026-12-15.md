# N6: GuardQSEEKingDeflection validation and actual 25M pack audit (Claude, 2026-12-15)

## 1. Candidate `e7c310c` (qsearch king-deflection guard) on RC1 — branch `claude/n6-see-king-deflection`
Only the qsearch guard was ported (no RFP hooks); option `GuardQSEEKingDeflection`, default 0 ⇒ tree-identical to RC1 (bench 9: 336,326 nodes both). Case 251: Guard=1 finds d8c8 at 25k (−51 cp); SF19 500k: 0 cp = reference.
| Check | RC1 | Guard=1 |
|---|---:|---:|
| 504 dev, 25k gross | 24 | 23 (1 rescued / 0 new, 2 changed moves) |
| 504 dev, 12 ms gross | 24 | 24 (1/1, 6 changed) |
| 515, 25k gross | 12 | 12 (0/0, 2 changed) |
| 515, 12 ms gross | 12 | 11 (1/0, 10 changed) |
| time-to-depth 13 (24 pos, 3 reps; KD_off time is 0.87× RC1 with identical nodes = measurement order/PGO noise; guard on: 0.95× nodes, 0.95× time) | – | – |
515 gate ran without the provenance audit file (null in the report); the pack audit below now supplies the exposure check.
**Non-regression SPRT vs RC1 (H512 both, 3+0.03, Overhead 0, bounds −5/0, 400 pairs): W/D/L 134/487/179, Elo −19.6 [−34.3, −4.9], LLR −1.52, formally inconclusive, forfeits cand 1 / base 2.** The interval lies entirely below 0 although only 2/504 fixed-node moves change; cause not established (possible time-cost of the guard in blitz or noise/PGO layout). **Not adopted.** The quality criteria were met (gross not higher), the strength criterion is not. Raw: `artifacts/n6-kd/`.

## 2. Actual H512-25M pack audit (`tools/n6_training_pack_audit.py` @ e23ab2e, pack broad-25m-try1, manifest d98ff8ff… verified, campaign sha b74962f8… = manifest source_campaign_sha256)
- Campaign↔teacher binding: all comparisons true (engine, net, hash MB, search params); scope = byte/parameter binding only.
- Rows 25,108,039 train / 2,849,078 val; WDL known for all; WDL 0/1/2 train 6.68M/11.86M/6.57M.
- Model fit on 4096 sampled rows per split vs pack labels: H256 MAE 56/54 cp, H512 80/81 cp (H512 sigmoid-MSE 0.0030/0.0031 vs H256 0.0022/0.0019 — the larger net fits the teacher labels less closely on this sample).
- **Label vs result conflict (full pack): 1,287,317 train records (5.1 %) and 146,059 validation records have an outcome opposite to the teacher score sign.** Teacher-sign reversals of the training target at λ=0.25: 1,276,644 train (5.1 %) of which 168,902 with |score| ≥ 100 cp and 59,776 with |score| ≥ 150 cp; at λ=0.05/0.1 reversals occur only for |score| < 100 cp (0 at ≥ 100). λ=0 has none by construction. Actual training used λ=0.25.
- Exposure (sampled 8,192 rows): 5 exact-or-mirrored network-key matches: 3 train + 1 validation with dev-suite roots, **1 train with a 515-holdout root (mirror)**. Matches are network keys (no special rights/counters), not proof of identical full FEN or game; no overlap proof either way for unsampled rows.
- Status in the manifest: `quarantine-not-training-approved`, `release_approved=false` (tool default); not a data QC pass.
Raw: `artifacts/n6-kd/actual-25m-pack-audit.json`, `campaign.json`, `independent-replay-qc-excerpt.txt` (the only existing independent check: 512 of 362,496 games replayed with python-chess).
No generation, no training, no engine change.
