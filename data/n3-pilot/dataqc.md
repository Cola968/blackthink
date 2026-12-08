# Data-quality report

pack manifest sha256 `31af1bb46b04a2d1f697becae1c546ea75a7cff05186208164be186d9c1a765b`, labels: own

| | train | validation |
|---|---|---|
| rows | 618720 | 65395 |
| games | 26817 | 2833 |
| rows per game (mean / p50 / p90 / max) | 23.1 / [22, 37, 81] | 23.1 / [22, 38, 76] |
| result stm loss/draw/win | [201593, 214701, 202426] | [22114, 21310, 21971] |
| |score| median / p90 / >500 cp | 167 / 672 / 0.184 | 168 / 673 / 0.182 |
| black to move | 0.495 | 0.497 |
| pieces p5 / p50 / p95 | [5, 19, 32] | [5, 19, 32] |
| rows per output bucket 0..7 | [40531, 80954, 79346, 75335, 75463, 79898, 90029, 97164] | [4067, 8223, 8636, 8092, 8160, 8619, 9285, 10313] |

label sanity (train): Spearman(score bin, mean result) = 0.9999999999999999; bins [np.float64(-900.0), np.float64(-700.0), np.float64(-500.0), np.float64(-300.0), np.float64(-100.0), np.float64(100.0), np.float64(300.0), np.float64(500.0), np.float64(700.0), np.float64(900.0)] -> [0.081, 0.092, 0.145, 0.233, 0.412, 0.57, 0.756, 0.85, 0.894, 0.903]

duplicates train 0, validation 0; train∩validation positions: 0; opening sets ['balanced_8ply.txt', 'balanced_8ply_confirm.txt', 'codex-openings-20261208.epd'] (3178 positions): train rows equal to an opening position 0, validation 0
weak buckets (< 500 training rows): []

gates: D1_pack_verified_no_split_overlap = PASS, D2_no_opening_position_in_train = PASS, D3_labels_sane = PASS, D4_weak_buckets_reported_not_failed = PASS, D5_no_duplicates = PASS, D6_side_to_move_balance = PASS
**all gates pass: True**
