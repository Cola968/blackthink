# H40 label-depth stability: actual independent same-teacher reference audit

**No evidence that H40 replacements improve over actual stored original labels** on this selected and quarantined cohort: old MAE43.72 CP, H40 44.14, old-minus-new paired equal-stratum mean −0.42 CP, bootstrap95% [−7.35,+6.27] (122 aligned CP references, six mate references excluded). Fresh reset at original10k/20k vs fresh40k improves +19.17 CP [10.67,28.42] (121), but stored source old label differs substantially from freshly reset same-budget label (only6/126 exact, mean absolute delta56.54 CP [46.95,67.07]). Original game history/TT/history retention and existing hard/accepted selection confound this comparison; no causal warm-TT claim. The 200k reference is own G3 proxy, not truth or gameplay/Elo. Preserve H40 as quarantine research, do not mass replace on this alone.

128 distinct original source GIDs/root orbits, 32 per hard/random × 10k/20k source. Source full original histories from ply12 disjoint exact current known union, new44,487 research keys, all8,205 current M source path keys. Earlier unavoidable common paths held as well. Every original row reconstructed CP/WDL/STM and source bytes, H40 actual updated first-segment row exact. Every 40k repeat exactly H40 CP/depth/played/PV-count plus static/FEN. 768 raw legal queries independently audited, 35,520,001 actual native nodes, one proven conditional +1, all worker exits0. Search wall42.25s; summed query per-core throughput ~0.612–0.695M nodes/s descriptive only. Outer runner result serialization failed after durable successful terminal (NumPy int64 JSON); offline recovery changed only NumPy scalar JSON serialization using exact immutable raw ledgers and same metrics function, no engine rerun. Independent raw replay and independently recomputed two primary bootstraps exact.

Fresh MAE2.5/5/10/20/40k =84.93/75.18/64.96/59.57/44.14. Common all-six aligned subset114 =83.46/75.07/65.85/60.82/44.07. Mean depth7.65/9.00/10.38/11.91/13.44/18.34. All source+PV paths **28,823** EVAL_ONLY SHA67911c4330e98d57a3ef06e886370d67be88c8e0460d81b7994d079f2fe3233e; whole128 original GIDs SHA64ecac2035e9db8cd77073bcd2427eece53e7a348ab0a96b82611bae74ac32d0. Existing H40 SEG2 and M live generation untouched; exact supplemental exclusion of these GIDs/paths required at final derivatives, no replacement of frozen cohorts. Stable raw source/proof ~6.2MiB in blackthink-audit/ram72/night/g4-h40-depth-stability-20261230/, not represented as full remote archive. Final audit SHA7fdd797117f46e3c7aaa571c5604759ccc943a51e386c1c462cdb67d7019209b, result SHA034b403d59e6ad6cf44545f12ca3072e13fd57180a0b3d21aae10abe33bcbe1b.

## Exact freeze, terminal, recovered metric and independent audit receipts

```
{
  "all_m_path_keys": 8205,
  "attempted_by_stratum": {
    "hard|10000": 37,
    "hard|20000": 40,
    "random|10000": 40,
    "random|20000": 48
  },
  "batch_proof_pins": {
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/g4-h40-own/run-v2/batch-1/independent-proof.json": "6cd90c369c3ce46b882157aed3edb3416eba8c568deb0025d858e1890a6fb98a",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/g4-h40-own/run-v2/batch-2/independent-proof.json": "70ca4c0f181a35ce40037dbbf514b9fe63037d263159fe2b4f155cd50afbf4d3",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/g4-h40-own/run-v2/batch-3/independent-proof.json": "7f895237b3ef433d71368c2be39ecb84ea2f82d97b681255604c8b3431c28edc",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/g4-h40-own/run-v2/batch-4/independent-proof.json": "7f45b397caa7057f1689403fd3ea4cde81008d95dfb28968f34dd2c64d4af933",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/g4-h40-own/run-v2/batch-5/independent-proof.json": "84964a90a07b8358e11f415c18936a8b4a76c9a46ee5e9cbfe7b546952144ef4"
  },
  "full_path_keys": 17529,
  "full_path_sha": "5a3cba5547b8e4f6b1b1960a17b39c49a5ade28e580492f741e905350b314451",
  "gids_sha": "64ecac2035e9db8cd77073bcd2427eece53e7a348ab0a96b82611bae74ac32d0",
  "hold_pins": {
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/endgame/corr-evidence-20261230/frozen/eval-only-source-game-ids.txt": "4f291624f767dcfc7847e0e3c1747347d8138a4253fb2d5215ea472ce5128ce4",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/endgame/corr-evidence-screen-20261230/frozen/eval-only-source-game-ids.txt": "d0f9f772515168f95b5d75b2a5f2064e5b44c7a71af4a1e31aa03ec3943c299f",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/endgame/corr-evidence-screen-20261230/prior-claim-hold-gids.txt": "b9609c41a5d393b5888cfe23724c3c2aa5870cfb574561f38ae1b295dc917c29",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/endgame/deep-midgame5-20261230/frozen/eval-only-source-game-ids.txt": "5ca89bc33c98e6b825162e38e67fccf8f2b59a8c37c1fdecb050f54f4a617a18",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/endgame/see-timed-frozen-20261230/eval-only-source-game-ids.txt": "355b8f6c7770524956f6f6fbd341cbaae81ee3361d8526a68459c014f9f83844",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/adaptive-eval-pilot-20261230/eval-only-source-game-ids.txt": "ed4d7caf559145e68222af610874abe5ab897a3f41cdd73143494bcc6b69bbad",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/direct-budget-eval-20261230/frozen/eval-only-source-game-ids.txt": "2b9b890ed2d277379fbb41bff232048c06b4bdee2873bd2b1ed94e947169b678",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/g4-h40-own/run-v2/smoke-eval-only/eval-source-gids.txt": "8136174d1916ae87c5de85d477d7bb578de403fb18d58c0cd3257dd66d28f082",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/g4-smoke-source-whole-holds-20261230/source-gids.txt": "d8bb0c4960390fdd47ac68cc034bcdda2d3de2993db6e836d2958da8737ce69c",
    "/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/g4-v2-final-known-quarantine/sealed-source-gids.txt": "95ecd6434dc450555a90bc71a63f0efdf49bd9b356cc19a5c55dce57d3106c42"
  },
  "known_union_sha": "0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720",
  "manifest_sha": "762ef80ba06ec51e485c6e6f4cab7942b267a8c09c16ad525cae4a6f63c18879",
  "new_eval_keys_sha": "3e1babae9537b45e7109933c20a594386a642afb10c12c8a01fee4a4b7b48d67",
  "original_first_h40_source_ids_sha": "873b46d575324758379293f4721513926cd8ac3c7c448293e6810ede4946c505",
  "pool_receipt_sha": "2064e449181ddea61347300807cd5b4eebaeb55453220188072ae69859aada56",
  "prior_held_gid_count": 2811,
  "production_pool_sha": "0284acb56e8cbf1814c280282e29b99bc1304875c9f92b96999134ebef2dae5d",
  "rejected": {
    "gid_or_root_hold_or_duplicate": 2,
    "source_path_protected_after11": 35
  },
  "seed": "RAM72-H40-DEPTH-STABILITY-20261230-v1",
  "selected": 128,
  "source_sha": "4442120f60b452a5529ba093cb1fe1b86fa7b27de9653bbfee41186fd43a8dd7",
  "status": "FROZEN_EVAL_ONLY_NO_QUERY_YET",
  "strata": {
    "hard|10000": 32,
    "hard|20000": 32,
    "random|10000": 32,
    "random|20000": 32
  },
  "wall_seconds": 28.324184062999848
}
{"codes":[0,0],"failure":null,"files":{"setup.json":"4a848fc8649c637e61dc3bf5dc4032d1f13533c37246387a02f454bb699400e4","worker-4.hex":"fabaa11cd04f3c2eac8315c685c3adfd5149a5b6642b329cb1ddc04257bf6979","worker-4.jsonl":"1b4ffbe3735eec3e9de4c71b348df4b7413a74ba64e7bebd5e119e6029642de8","worker-4.raw":"6a84711053e1ca37ed4fb19023d4dc83fa932590ea2c4b7cde7e2baafd1866f2","worker-5.hex":"c6433b76d4a4aa2882bb699bf73fa702fcfd934eeb3e01212523406869d6d458","worker-5.jsonl":"236a2250ea3c89fc24b9ccb647253b82674123a25416aef5448a640da0f5a1ad","worker-5.raw":"7c57d21bbbdfb6bce672ea7b5bc346e97daa7134b25ff73e40ce1e90e52d3065"},"wall_seconds":42.24918885700026}
{
  "actual_native_nodes": 35520001,
  "bootstrap_reps": 10000,
  "bootstrap_seed": 202612309950,
  "common_aligned_cp_exact_all_six": 114,
  "h40_exact_40k_parity": 128,
  "h40_stored_bias": {
    "ci95": [
      -10.8916796875,
      10.010651041666662
    ],
    "mean": -0.49635416666666643,
    "n": 122,
    "stratum_n": [
      30,
      30,
      30,
      32
    ]
  },
  "h40_stored_mae": {
    "ci95": [
      37.12235677083333,
      51.673984374999996
    ],
    "mean": 44.1390625,
    "n": 122,
    "stratum_n": [
      30,
      30,
      30,
      32
    ]
  },
  "old_stored_bias": {
    "ci95": [
      -9.413111979166667,
      11.448229166666664
    ],
    "mean": 1.040104166666667,
    "n": 122,
    "stratum_n": [
      30,
      30,
      30,
      32
    ]
  },
  "old_stored_mae": {
    "ci95": [
      37.08899739583333,
      50.901653645833335
    ],
    "mean": 43.71927083333333,
    "n": 122,
    "stratum_n": [
      30,
      30,
      30,
      32
    ]
  },
  "old_vs_fresh_origin_budget_abs_delta": {
    "ci95": [
      46.954857610887096,
      67.0716292842742
    ],
    "mean": 56.54410282258065,
    "n": 126,
    "stratum_n": [
      31,
      31,
      32,
      32
    ]
  },
  "old_vs_fresh_origin_budget_exact_cp": 6,
  "paired_fresh_same_ori_budget_minus40k_abs_error": {
    "ci95": [
      10.67492007902299,
      28.42020653735632
    ],
    "mean": 19.172880747126435,
    "n": 121,
    "stratum_n": [
      29,
      30,
      30,
      32
    ]
  },
  "per_budget": {
    "10000": {
      "aligned": 126,
      "all_128_played_agreement": 63,
      "bestmove_agreement": {
        "ci95": [
          0.4125504032258065,
          0.5874495967741935
        ],
        "mean": 0.5002520161290323,
        "n": 126,
        "stratum_n": [
          31,
          32,
          32,
          31
        ]
      },
      "bias": {
        "ci95": [
          -8.406041898405636,
          23.401606182795696
        ],
        "mean": 7.183592880978866,
        "n": 120,
        "stratum_n": [
          29,
          30,
          30,
          31
        ]
      },
      "common_complete_mae": 65.85087719298245,
      "exact_nodes": 128,
      "mae": {
        "ci95": [
          54.64747728958102,
          76.24705135335557
        ],
        "mean": 64.96303299962922,
        "n": 120,
        "stratum_n": [
          29,
          30,
          30,
          31
        ]
      },
      "mate": 0,
      "mean_depth": 10.375,
      "median_query_seconds": 0.010668931499822065,
      "native_nodes": 1280000,
      "short": 0,
      "sign_agreement": {
        "ci95": [
          0.9357358870967742,
          0.9921875
        ],
        "mean": 0.9679939516129032,
        "n": 126,
        "stratum_n": [
          31,
          32,
          32,
          31
        ]
      },
      "wall_seconds": 1.842058733003796
    },
    "20000": {
      "aligned": 125,
      "all_128_played_agreement": 72,
      "bestmove_agreement": {
        "ci95": [
          0.48184979838709674,
          0.6563176243279569
        ],
        "mean": 0.5693548387096774,
        "n": 125,
        "stratum_n": [
          30,
          31,
          32,
          32
        ]
      },
      "bias": {
        "ci95": [
          -9.592779274425288,
          19.099903017241367
        ],
        "mean": 4.220563936781609,
        "n": 121,
        "stratum_n": [
          29,
          30,
          30,
          32
        ]
      },
      "common_complete_mae": 60.81578947368421,
      "exact_nodes": 128,
      "mae": {
        "ci95": [
          49.78337284482758,
          69.97830280172414
        ],
        "mean": 59.569701867816086,
        "n": 121,
        "stratum_n": [
          29,
          30,
          30,
          32
        ]
      },
      "mate": 0,
      "mean_depth": 11.90625,
      "median_query_seconds": 0.020665978503529914,
      "native_nodes": 2560000,
      "short": 0,
      "sign_agreement": {
        "ci95": [
          0.9447916666666667,
          1.0
        ],
        "mean": 0.9760416666666667,
        "n": 125,
        "stratum_n": [
          30,
          31,
          32,
          32
        ]
      },
      "wall_seconds": 3.8878659100009827
    },
    "200000": {
      "aligned": 128,
      "all_128_played_agreement": 128,
      "bestmove_agreement": {
        "ci95": [
          1.0,
          1.0
        ],
        "mean": 1.0,
        "n": 128,
        "stratum_n": [
          32,
          32,
          32,
          32
        ]
      },
      "bias": {
        "ci95": [
          0.0,
          0.0
        ],
        "mean": 0.0,
        "n": 122,
        "stratum_n": [
          30,
          30,
          30,
          32
        ]
      },
      "common_complete_mae": 0,
      "exact_nodes": 128,
      "mae": {
        "ci95": [
          0.0,
          0.0
        ],
        "mean": 0.0,
        "n": 122,
        "stratum_n": [
          30,
          30,
          30,
          32
        ]
      },
      "mate": 6,
      "mean_depth": 18.34375,
      "median_query_seconds": 0.22392297300029895,
      "native_nodes": 25600000,
      "short": 0,
      "sign_agreement": {
        "ci95": [
          1.0,
          1.0
        ],
        "mean": 1.0,
        "n": 128,
        "stratum_n": [
          32,
          32,
          32,
          32
        ]
      },
      "wall_seconds": 38.325206745023024
    },
    "2500": {
      "aligned": 126,
      "all_128_played_agreement": 47,
      "bestmove_agreement": {
        "ci95": [
          0.2930947580645161,
          0.46118951612903225
        ],
        "mean": 0.373991935483871,
        "n": 126,
        "stratum_n": [
          31,
          31,
          32,
          32
        ]
      },
      "bias": {
        "ci95": [
          -1.374238954741378,
          39.78891118893678
        ],
        "mean": 18.622647270114943,
        "n": 120,
        "stratum_n": [
          29,
          29,
          30,
          32
        ]
      },
      "common_complete_mae": 83.45614035087719,
      "exact_nodes": 128,
      "mae": {
        "ci95": [
          71.47591774425287,
          99.95982579022987
        ],
        "mean": 84.92843031609195,
        "n": 120,
        "stratum_n": [
          29,
          29,
          30,
          32
        ]
      },
      "mate": 0,
      "mean_depth": 7.6484375,
      "median_query_seconds": 0.0029485075028787833,
      "native_nodes": 320000,
      "short": 0,
      "sign_agreement": {
        "ci95": [
          0.9211189516129032,
          0.9919354838709677
        ],
        "mean": 0.9604334677419355,
        "n": 126,
        "stratum_n": [
          31,
          31,
          32,
          32
        ]
      },
      "wall_seconds": 0.5228242959856289
    },
    "40000": {
      "aligned": 128,
      "all_128_played_agreement": 82,
      "bestmove_agreement": {
        "ci95": [
          0.5546875,
          0.71875
        ],
        "mean": 0.640625,
        "n": 128,
        "stratum_n": [
          32,
          32,
          32,
          32
        ]
      },
      "bias": {
        "ci95": [
          -10.8916796875,
          10.010651041666662
        ],
        "mean": -0.49635416666666643,
        "n": 122,
        "stratum_n": [
          30,
          30,
          30,
          32
        ]
      },
      "common_complete_mae": 44.07017543859649,
      "exact_nodes": 128,
      "mae": {
        "ci95": [
          37.12235677083333,
          51.673984374999996
        ],
        "mean": 44.1390625,
        "n": 122,
        "stratum_n": [
          30,
          30,
          30,
          32
        ]
      },
      "mate": 0,
      "mean_depth": 13.4375,
      "median_query_seconds": 0.04255241100327112,
      "native_nodes": 5120000,
      "short": 0,
      "sign_agreement": {
        "ci95": [
          0.9453125,
          1.0
        ],
        "mean": 0.9765625,
        "n": 128,
        "stratum_n": [
          32,
          32,
          32,
          32
        ]
      },
      "wall_seconds": 7.882887930034485
    },
    "5000": {
      "aligned": 125,
      "all_128_played_agreement": 54,
      "bestmove_agreement": {
        "ci95": [
          0.3450100806451613,
          0.5199155745967741
        ],
        "mean": 0.4327116935483871,
        "n": 125,
        "stratum_n": [
          31,
          31,
          32,
          31
        ]
      },
      "bias": {
        "ci95": [
          -9.768744901742677,
          28.306240266963293
        ],
        "mean": 8.925917686318133,
        "n": 119,
        "stratum_n": [
          29,
          29,
          30,
          31
        ]
      },
      "common_complete_mae": 75.0701754385965,
      "exact_nodes": 127,
      "mae": {
        "ci95": [
          62.96517102335929,
          88.10803253615127
        ],
        "mean": 75.1779013718947,
        "n": 119,
        "stratum_n": [
          29,
          29,
          30,
          31
        ]
      },
      "mate": 0,
      "mean_depth": 9,
      "median_query_seconds": 0.005511426999873947,
      "native_nodes": 640001,
      "short": 0,
      "sign_agreement": {
        "ci95": [
          0.935483870967742,
          0.9919354838709677
        ],
        "mean": 0.967741935483871,
        "n": 125,
        "stratum_n": [
          31,
          31,
          32,
          31
        ]
      },
      "wall_seconds": 1.0404012799845077
    }
  },
  "primary_old_minus_h40_abs_error": {
    "ci95": [
      -7.349518229166667,
      6.266093749999993
    ],
    "mean": -0.41979166666666656,
    "n": 122,
    "stratum_n": [
      30,
      30,
      30,
      32
    ]
  },
  "queries": 768,
  "reference_aligned_cp_exact": 122,
  "static_mae": {
    "ci95": [
      143.0962109375,
      181.509609375
    ],
    "mean": 161.97968749999998,
    "n": 122,
    "stratum_n": [
      30,
      30,
      30,
      32
    ]
  },
  "status": "COMPLETE_EVAL_ONLY_REFERENCE_PROXY",
  "strata": {
    "hard|10000": {
      "fresh_mae": {
        "10000": 94.24137931034483,
        "20000": 76.55172413793103,
        "200000": 0,
        "2500": 110.13793103448276,
        "40000": 54.3,
        "5000": 100
      },
      "h40_mae": 54.3,
      "n": 32,
      "numeric_n": 30,
      "old_mae": 52.6,
      "old_to_h40_gain": -1.7
    },
    "hard|20000": {
      "fresh_mae": {
        "10000": 70.73333333333333,
        "20000": 64.03333333333333,
        "200000": 0,
        "2500": 108.58620689655173,
        "40000": 44.63333333333333,
        "5000": 100.89655172413794
      },
      "h40_mae": 44.63333333333333,
      "n": 32,
      "numeric_n": 30,
      "old_mae": 41.5,
      "old_to_h40_gain": -3.1333333333333333
    },
    "random|10000": {
      "fresh_mae": {
        "10000": 51.2,
        "20000": 52.6,
        "200000": 0,
        "2500": 54.833333333333336,
        "40000": 42.96666666666667,
        "5000": 45.266666666666666
      },
      "h40_mae": 42.96666666666667,
      "n": 32,
      "numeric_n": 30,
      "old_mae": 49.93333333333333,
      "old_to_h40_gain": 6.966666666666667
    },
    "random|20000": {
      "fresh_mae": {
        "10000": 43.67741935483871,
        "20000": 45.09375,
        "200000": 0,
        "2500": 66.15625,
        "40000": 34.65625,
        "5000": 54.54838709677419
      },
      "h40_mae": 34.65625,
      "n": 32,
      "numeric_n": 32,
      "old_mae": 30.84375,
      "old_to_h40_gain": -3.8125
    }
  }
}
{
  "all_eval_keys": 28823,
  "conditional_plus_one": 1,
  "error_count": 0,
  "errors": [],
  "fresh_bootstrap": {
    "ci95": [
      10.67492007902299,
      28.42020653735632
    ],
    "mean": 19.172880747126435,
    "n": 121,
    "stratum_n": [
      29,
      30,
      30,
      32
    ]
  },
  "h40_exact_40k_parity": 128,
  "keys_sha": "67911c4330e98d57a3ef06e886370d67be88c8e0460d81b7994d079f2fe3233e",
  "ledger_nodes": 35520001,
  "manifest_sha": "762ef80ba06ec51e485c6e6f4cab7942b267a8c09c16ad525cae4a6f63c18879",
  "primary_bootstrap": {
    "ci95": [
      -7.349518229166667,
      6.266093749999993
    ],
    "mean": -0.41979166666666656,
    "n": 122,
    "stratum_n": [
      30,
      30,
      30,
      32
    ]
  },
  "queries_raw": 768,
  "queries_verified": 768,
  "raw_files": {
    "worker-4.jsonl": "1b4ffbe3735eec3e9de4c71b348df4b7413a74ba64e7bebd5e119e6029642de8",
    "worker-4.raw": "6a84711053e1ca37ed4fb19023d4dc83fa932590ea2c4b7cde7e2baafd1866f2",
    "worker-5.jsonl": "236a2250ea3c89fc24b9ccb647253b82674123a25416aef5448a640da0f5a1ad",
    "worker-5.raw": "7c57d21bbbdfb6bce672ea7b5bc346e97daa7134b25ff73e40ce1e90e52d3065"
  },
  "raw_nodes": 35520001,
  "result_sha": "034b403d59e6ad6cf44545f12ca3072e13fd57180a0b3d21aae10abe33bcbe1b",
  "runner_eval_keys": 11877,
  "source_full_keys": 17529,
  "source_gid_sha": "64ecac2035e9db8cd77073bcd2427eece53e7a348ab0a96b82611bae74ac32d0",
  "status": "COMPLETE_CLEAN_EVAL_ONLY",
  "terminal_sha": "24fc71ad9469a492a6c72d4793b208499722869b1320f148e2f4bddc170a9538",
  "wall_seconds": 44.39804005000042
}
41255e9d5a1b10e3f550f2c8ceb27cf612b54e4de1656abba400052b7ce8220d  blackthink-audit/ram72/night/g4-h40-depth-stability-20261230/run.log
fe7e177cc2e02a5d2f367496b15f667d74410ba78b230866fb5515c9e8d86415  blackthink-audit/ram72/night/g4-h40-depth-stability-20261230/recover_metrics.py
be6127295a545568940bbfe3be883c0f9788f6a31645f0c5fa2c55b144dab730  blackthink-audit/ram72/night/g4-h40-depth-stability-20261230/audit.py

```
