# Data-quality report

pack manifest sha256 `c6f13684e34f3840fbce356c33721820ccc2a4d0baad368c129543890c5c3037`, labels: own

| | train | validation |
|---|---|---|
| rows | 99023 | 10759 |
| games | 5785 | 640 |
| rows per game (mean / p50 / p90 / max) | 17.1 / [16, 27, 57] | 16.8 / [16, 26, 50] |
| result stm loss/draw/win | [29255, 33087, 36681] | [3078, 3503, 4178] |
| |score| median / p90 / >500 cp | 143 / 630 / 0.158 | 159 / 658 / 0.173 |
| black to move | 0.000 | 0.000 |
| pieces p5 / p50 / p95 | [5, 21, 32] | [6, 20, 32] |
| rows per output bucket 0..7 | [5386, 11434, 11349, 11491, 12284, 13341, 15596, 18142] | [528, 1358, 1220, 1272, 1399, 1348, 1760, 1874] |

label sanity (train): Spearman(score bin, mean result) = 0.9999999999999999; bins [np.float64(-900.0), np.float64(-700.0), np.float64(-500.0), np.float64(-300.0), np.float64(-100.0), np.float64(100.0), np.float64(300.0), np.float64(500.0), np.float64(700.0), np.float64(900.0)] -> [0.033, 0.069, 0.113, 0.223, 0.411, 0.565, 0.772, 0.888, 0.938, 0.95]

train duplicates: 4; train∩validation positions: 0; opening sets ['balanced_8ply.txt', 'balanced_8ply_confirm.txt', 'codex-openings-20261208.epd'] (3178 positions): train rows equal to an opening position 0, validation 0
weak buckets (< 500 training rows): []

gates: D1_pack_verified_no_split_overlap = PASS, D2_no_opening_position_in_train = PASS, D3_labels_sane = PASS, D4_weak_buckets_reported_not_failed = PASS, D5_no_duplicates_in_train = FAIL
**all gates pass: False**
