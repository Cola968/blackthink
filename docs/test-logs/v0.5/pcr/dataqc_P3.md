# Data-quality report

pack manifest sha256 `6cbc7c89a65cbf89b4e78532aafea343839542dd2c74794eab46a18e6b9870d2`, labels: own

| | train | validation |
|---|---|---|
| rows | 158198 | 17178 |
| games | 7194 | 791 |
| rows per game (mean / p50 / p90 / max) | 22.0 / [21, 36, 79] | 21.7 / [20, 35, 73] |
| result stm loss/draw/win | [53059, 51927, 53212] | [5696, 5751, 5731] |
| |score| median / p90 / >500 cp | 160 / 658 / 0.174 | 158 / 653 / 0.174 |
| black to move | 0.496 | 0.499 |
| pieces p5 / p50 / p95 | [5, 20, 32] | [5, 20, 32] |
| rows per output bucket 0..7 | [10107, 19879, 19277, 19340, 19714, 20662, 23037, 26182] | [1035, 2086, 2256, 2097, 2179, 2183, 2446, 2896] |

label sanity (train): Spearman(score bin, mean result) = 0.9999999999999999; bins [np.float64(-900.0), np.float64(-700.0), np.float64(-500.0), np.float64(-300.0), np.float64(-100.0), np.float64(100.0), np.float64(300.0), np.float64(500.0), np.float64(700.0), np.float64(900.0)] -> [0.048, 0.07, 0.116, 0.231, 0.414, 0.568, 0.762, 0.875, 0.924, 0.949]

duplicates train 0, validation 0; train∩validation positions: 0; opening sets ['balanced_8ply.txt', 'balanced_8ply_confirm.txt', 'codex-openings-20261208.epd'] (3178 positions): train rows equal to an opening position 0, validation 0
weak buckets (< 500 training rows): []

gates: D1_pack_verified_no_split_overlap = PASS, D2_no_opening_position_in_train = PASS, D3_labels_sane = PASS, D4_weak_buckets_reported_not_failed = PASS, D5_no_duplicates = PASS, D6_side_to_move_balance = PASS
**all gates pass: True**
