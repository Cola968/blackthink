# Data-quality report

pack manifest sha256 `1ff8d21daa6dab0dada09ce8b2c6a2252830f28ada761495711104565be6d079`, labels: own

| | train | validation |
|---|---|---|
| rows | 6276 | 803 |
| games | 262 | 33 |
| rows per game (mean / p50 / p90 / max) | 24.0 / [22, 38, 70] | 24.3 / [23, 38, 50] |
| result stm loss/draw/win | [2073, 2116, 2087] | [237, 343, 223] |
| |score| median / p90 / >500 cp | 151 / 624 / 0.161 | 194 / 622 / 0.210 |
| black to move | 0.494 | 0.496 |
| pieces p5 / p50 / p95 | [5, 19, 32] | [4, 20, 32] |
| rows per output bucket 0..7 | [524, 838, 779, 721, 707, 793, 912, 1002] | [88, 72, 101, 101, 69, 121, 120, 131] |

label sanity (train): Spearman(score bin, mean result) = 0.9999999999999999; bins [np.float64(-900.0), np.float64(-700.0), np.float64(-500.0), np.float64(-300.0), np.float64(-100.0), np.float64(100.0), np.float64(300.0), np.float64(500.0), np.float64(700.0), np.float64(900.0)] -> [0.025, 0.077, 0.155, 0.249, 0.394, 0.59, 0.755, 0.837, 0.919, 0.99]

duplicates train 0, validation 0; train∩validation positions: 0; opening sets ['balanced_8ply.txt', 'balanced_8ply_confirm.txt', 'codex-openings-20261208.epd'] (3178 positions): train rows equal to an opening position 0, validation 0
weak buckets (< 500 training rows): []

gates: D1_pack_verified_no_split_overlap = PASS, D2_no_opening_position_in_train = PASS, D3_labels_sane = PASS, D4_weak_buckets_reported_not_failed = PASS, D5_no_duplicates = PASS, D6_side_to_move_balance = PASS
**all gates pass: True**
