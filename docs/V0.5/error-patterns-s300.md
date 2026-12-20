# Critical-move pattern analysis (n_crit=361, base sample=6000 BT moves not decided)

| feature | critical % [95 % CI] | base % | odds ratio | note |
|---|---|---|---|---|
| own_king_in_check | 2.5 [1.3,4.7] | 5.1 | 0.50 | CI excludes base |
| pawn_count_le6 | 16.1 [12.6,20.2] | 29.0 | 0.47 | CI excludes base |
| own_passed_pawn | 41.0 [36.0,46.1] | 24.8 | 2.10 | CI excludes base |
| enemy_passed_pawn | 32.4 [27.8,37.4] | 20.4 | 1.87 | CI excludes base |
| king_moved_or_castle | 10.2 [7.5,13.8] | 15.9 | 0.61 | CI excludes base |
| pawn_move | 14.1 [10.9,18.1] | 20.7 | 0.64 | CI excludes base |
| capture | 11.1 [8.2,14.7] | 15.2 | 0.70 | CI excludes base |
| material_up | 31.0 [26.5,36.0] | 23.9 | 1.43 | CI excludes base |
| queens_on | 67.9 [62.9,72.5] | 57.6 | 1.55 | CI excludes base |
| material_down | 21.6 [17.7,26.1] | 18.7 | 1.20 |  |
| piece_hung_after | 4.4 [2.7,7.1] | 5.1 | 0.89 |  |
| check_given | 8.0 [5.7,11.3] | 7.6 | 1.08 |  |
| we_attack_enemy_king_zone | 23.5 [19.5,28.2] | 22.2 | 1.09 |  |
| quiet | 81.7 [77.4,85.4] | 78.1 | 1.24 |  |
| own_king_zone_attacked | 22.4 [18.4,27.0] | 22.2 | 1.02 |  |

## Critical per 1000 comparable BT moves by game group
| group | critical | BT moves | per 1000 |
|---|---|---|---|
| blackmarlin-5.0 | 14 | 1848 | 7.6 |
| cadie-2.1 | 11 | 1639 | 6.7 |
| confirm-h512-a13c0-vs-h512-a11w | 39 | 2391 | 16.3 |
| drofa-4.1.0 | 30 | 2002 | 15.0 |
| h512-a13c0-vs-h512-a12c0 | 30 | 1422 | 21.1 |
| h512-a13c0-vs-h512-a12c0-stc | 55 | 2625 | 21.0 |
| koivisto-8.0 | 3 | 169 | 17.8 |
| princhess-0.19.0 | 85 | 6520 | 13.0 |
| stash-25 | 3 | 174 | 17.2 |
| stash-30 | 13 | 486 | 26.7 |
| stash-33 | 25 | 1400 | 17.9 |
| stash-37 | 17 | 1227 | 13.9 |
| zangdar-2.30 | 36 | 2237 | 16.1 |