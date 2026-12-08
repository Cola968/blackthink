# Data-quality report

pack manifest sha256 `12695d996e0b8d61faa80db5212785bdf1a6079c2609bc426d1a86f39b41dae5`, labels: teacher

| | train | validation |
|---|---|---|
| rows | 100327 | 11358 |
| games | 4354 | 491 |
| rows per game (mean / p50 / p90 / max) | 23.0 / [22, 37, 78] | 23.1 / [22, 36, 69] |
| result stm loss/draw/win | [33713, 33408, 33206] | [3798, 3797, 3763] |
| |score| median / p90 / >500 cp | 146 / 642 / 0.163 | 153 / 652 / 0.172 |
| black to move | 0.495 | 0.498 |
| pieces p5 / p50 / p95 | [5, 21, 32] | [5, 20, 32] |
| rows per output bucket 0..7 | [5531, 11674, 11906, 11645, 12231, 13515, 15244, 18581] | [626, 1463, 1279, 1455, 1391, 1411, 1713, 2020] |

label sanity (train): Spearman(score bin, mean result) = 0.9999999999999999; bins [np.float64(-900.0), np.float64(-700.0), np.float64(-500.0), np.float64(-300.0), np.float64(-100.0), np.float64(100.0), np.float64(300.0), np.float64(500.0), np.float64(700.0), np.float64(900.0)] -> [0.041, 0.055, 0.11, 0.23, 0.419, 0.567, 0.76, 0.887, 0.941, 0.952]

duplicates train 0, validation 0; train∩validation positions: 0; opening sets ['balanced_8ply.txt', 'balanced_8ply_confirm.txt', 'codex-openings-20261208.epd'] (3178 positions): train rows equal to an opening position 0, validation 0
weak buckets (< 500 training rows): []

gates: D1_pack_verified_no_split_overlap = PASS, D2_no_opening_position_in_train = PASS, D3_labels_sane = PASS, D4_weak_buckets_reported_not_failed = PASS, D5_no_duplicates = PASS, D6_side_to_move_balance = PASS
**all gates pass: True**
