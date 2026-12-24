# Data-quality report

pack manifest sha256 `c62efacc7232fda6bf690262b304cc364e5da2ca629ffb8ec0d23a3107f0d2c8`, labels: own

| | train | validation |
|---|---|---|
| rows | 133516 | 14835 |
| games | 5783 | 637 |
| rows per game (mean / p50 / p90 / max) | 23.1 / [22, 37, 78] | 23.3 / [22, 36, 69] |
| result stm loss/draw/win | [44953, 44236, 44327] | [4924, 5085, 4826] |
| |score| median / p90 / >500 cp | 142 / 634 / 0.158 | 150 / 639 / 0.164 |
| black to move | 0.495 | 0.499 |
| pieces p5 / p50 / p95 | [5, 21, 32] | [5, 20, 32] |
| rows per output bucket 0..7 | [7221, 15671, 15674, 15439, 16532, 18074, 20470, 24435] | [837, 1878, 1718, 1864, 1784, 1907, 2250, 2597] |

label sanity (train): Spearman(score bin, mean result) = 0.9999999999999999; bins [np.float64(-900.0), np.float64(-700.0), np.float64(-500.0), np.float64(-300.0), np.float64(-100.0), np.float64(100.0), np.float64(300.0), np.float64(500.0), np.float64(700.0), np.float64(900.0)] -> [0.041, 0.057, 0.11, 0.224, 0.421, 0.566, 0.769, 0.889, 0.943, 0.954]

duplicates train 0, validation 0; train∩validation positions: 0; opening sets ['balanced_8ply.txt', 'balanced_8ply_confirm.txt', 'codex-openings-20261208.epd'] (3178 positions): train rows equal to an opening position 0, validation 0
weak buckets (< 500 training rows): []

gates: D1_pack_verified_no_split_overlap = PASS, D2_no_opening_position_in_train = PASS, D3_labels_sane = PASS, D4_weak_buckets_reported_not_failed = PASS, D5_no_duplicates = PASS, D6_side_to_move_balance = PASS
**all gates pass: True**
