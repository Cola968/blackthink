# Data-quality report

pack manifest sha256 `a11287f3e0d1b5c28a109db25e4262818550c341713aafc8f07c9977bfb926fa`, labels: own

| | train | validation |
|---|---|---|
| rows | 100407 | 11365 |
| games | 4354 | 491 |
| rows per game (mean / p50 / p90 / max) | 23.1 / [22, 37, 78] | 23.1 / [22, 36, 69] |
| result stm loss/draw/win | [33738, 33422, 33247] | [3801, 3799, 3765] |
| |score| median / p90 / >500 cp | 144 / 632 / 0.158 | 150 / 642 / 0.166 |
| black to move | 0.495 | 0.497 |
| pieces p5 / p50 / p95 | [5, 21, 32] | [5, 20, 32] |
| rows per output bucket 0..7 | [5568, 11682, 11922, 11652, 12237, 13520, 15245, 18581] | [631, 1463, 1281, 1455, 1391, 1411, 1713, 2020] |

label sanity (train): Spearman(score bin, mean result) = 0.9999999999999999; bins [np.float64(-900.0), np.float64(-700.0), np.float64(-500.0), np.float64(-300.0), np.float64(-100.0), np.float64(100.0), np.float64(300.0), np.float64(500.0), np.float64(700.0), np.float64(900.0)] -> [0.041, 0.056, 0.109, 0.229, 0.419, 0.566, 0.763, 0.888, 0.945, 0.953]

duplicates train 0, validation 0; train∩validation positions: 0; opening sets ['balanced_8ply.txt', 'balanced_8ply_confirm.txt', 'codex-openings-20261208.epd'] (3178 positions): train rows equal to an opening position 0, validation 0
weak buckets (< 500 training rows): []

gates: D1_pack_verified_no_split_overlap = PASS, D2_no_opening_position_in_train = PASS, D3_labels_sane = PASS, D4_weak_buckets_reported_not_failed = PASS, D5_no_duplicates = PASS, D6_side_to_move_balance = PASS
**all gates pass: True**
