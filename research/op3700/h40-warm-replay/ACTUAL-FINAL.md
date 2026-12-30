# Historical warm search-context replay — actual independent exact parity

The prior H40 audit found stored historical 10k/20k labels as close to own200k reference as new cold40k labels, while cold same-budget searches were worse. Exact historical corrected V2 source configure EvalFile/Threads1/Hash64 then Python-chess play(game=gid, ponder=False); current python-chess1.11.2 protocol newgame/isready once per GID then full original legal position history and go nodes each ply. G3 Search::clear resets TT including generation and search histories; each search resets stack/low-ply/eval but retains TT, main/capture/pawn/continuation/correction histories within a GID. Old raw PV not retained, so comparable actual historical logged fields only.

Deterministic 16-root balanced subset of prior 128 EVAL_ONLY source GIDs; four each hard/random × source10k/20k, ranked by fixed hash before queries, <=80 original searched plies. Exact 778 historical go calls, 32 cold controls, 12,280,001 actual native nodes (one bounded +1), search wall21.057s. 16/16 full historical sequences and 778/778 all logged move/CP/nodes/completed-depth/alignment fields exact; no mismatched context. Selected historical labels exact16/16. Cold Hash16 exact previous study16/16; cold Hash64 and16 equal complete normalized query dictionaries16/16. No match or training.

Same16 existing own200k aligned CP references: stored old/warm64 MAE39.0625 CP, cold64/cold16 MAE65.5; paired cold64−warm64 =26.4375 CP. Sign agreement warm16/16 vs cold14/16; deep bestmove agreement warm4/16 vs cold5/16; warm vs cold same played move7/16. Small selected cohort, descriptive. **Search-context bundle**, not isolated TT-only or history-only cause; Hash size alone not explaining these sampled cold searches. Own200k reference is proxy, not game truth; no Elo/strength or training claim.

Independent raw audit exact log order, legal PV, telemetry and selected error arithmetic, receipt SHA dc23570ac045b22b837a61a7978fe684cef94749b67206b2327048034586805a. Combined prior depth+warm EVAL_ONLY **47,299** keys SHA56d0265687e8ac771288b3072bc4f21eac3d973f17a0ac69d0a02c168312a61f, new18,476 vs old28,823. Stable local blackthink-audit/ram72/night/g4-h40-warm-replay-20261230/audit/combined-depth-and-warm-eval-only-orbits.hex. All same128 whole original source GIDs remain held SHA64ecac2035e9db8cd77073bcd2427eece53e7a348ab0a96b82611bae74ac32d0. Existing production/H40 frozen cohorts untouched, exact final supplemental exclusion required. Raw retained stable locally, not falsely represented as fully uploaded remote archive.

## Exact freeze, runner and independent actual receipts

```
{
  "cold_queries": 32,
  "conditional_upper_nodes": 12280810,
  "count": 16,
  "excluded": {
    "searched_plies_over80": 1
  },
  "historical_queries": 778,
  "manifest_sha": "69fafa1fdeaba7bdd40e07abe7e462fd7cf65168c7553e168f45446bbd01d957",
  "nominal_native_nodes": 12280000,
  "prior_audit_sha": "7fdd797117f46e3c7aaa571c5604759ccc943a51e386c1c462cdb67d7019209b",
  "prior_gid_hold_sha": "64ecac2035e9db8cd77073bcd2427eece53e7a348ab0a96b82611bae74ac32d0",
  "prior_manifest_sha": "762ef80ba06ec51e485c6e6f4cab7942b267a8c09c16ad525cae4a6f63c18879",
  "seed": "RAM72-H40-WARM-REPLAY-v1",
  "source_sha": "26d62c7ffdc136e1237213816580014f78872b6ad7a417eaca26e6f7c784f56e",
  "status": "FROZEN_EVAL_ONLY_NO_QUERY_YET",
  "strata": {
    "hard|10000": 4,
    "hard|20000": 4,
    "random|10000": 4,
    "random|20000": 4
  },
  "wall_seconds": 1.8617692479965626
}
{"cap":35000000,"cold":"Fresh ucinewgame+Clear Hash at Hash64 and Hash16, identical full history, previous cold16 semantic exact parity, reference previous own200k. CP numeric includes aligned full-budget CP only; no mate conversion. Paired MAE descriptive on exact-context vs mismatched subsets only, no Elo/TT-only claim.","cpus":[4,5],"engine_sha":"2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa","freeze_receipt_sha":"1efb565be2da726a0a98fb74c67d818dce60d3500b88dd24fcc9711d71f98796","historical_protocol":"Original V2 Python-chess per-GID ucinewgame/isready once, Hash64/default options, original full position sequence go nodes, no per-move reset. Historical PV not stored; exact logged fields only. Force original position sequence even if replay diverges, classify entire later warm state not exact.","manifest_sha":"69fafa1fdeaba7bdd40e07abe7e462fd7cf65168c7553e168f45446bbd01d957","net_sha":"73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1","runner_sha":"6d025900d3345e6cc26ab3d28ec3e8fb458c179f50b3d57d6f109d0cc33aee0e","status":"EVAL_ONLY"}
{"codes":[0,0],"failure":null,"files":{"setup.json":"be6859e65fad4e430fdc5cdd2f42e970792d7410518b959a9309325a4e3f4f9f","worker-4.hex":"231e8cf95656f07c4a48dc32478dd286a43d5b18aa63e64236b162c1c8855909","worker-4.jsonl":"96a5b1da07f7beba96d389eb05aa11d0313af2a86a29e7879b534fba32ffb48b","worker-4.raw":"d09d4d8dc7c4e917850feb3fa91b757eae664ac9d7dea65de1e19b22ef32e760","worker-5.hex":"54ff0fdb5170057dc40c90e58a380db7222fb07b29664758a49922f44ca06df1","worker-5.jsonl":"8b7ecb5bf6124e9c617bbfa58179cda25ab7828cb26eaf78f0b80a3a39fbb8ef","worker-5.raw":"33732f8896a5108effac29373a48dd58647820d10221602b972da6d4dca638e2"},"wall_seconds":21.057017573999474}
{
  "actual_native_nodes": 12280001,
  "all_historical_queries": 778,
  "cold16_prev_exact": 16,
  "first_mismatch_by_root": {},
  "full_sequence_parity": 16,
  "historical_field_match_counts": {
    "aligned": 778,
    "all_fields_exact": 778,
    "completed_depth": 778,
    "cp": 778,
    "nodes": 778,
    "uci": 778
  },
  "mismatched_sequence": 0,
  "queries": 810,
  "selected_historical_exact_fields": 16,
  "status": "COMPLETE_EVAL_ONLY",
  "subsets": {
    "all_descriptive": {
      "bestmove_agreement": {
        "cold16": {
          "agreement": 0.3125,
          "n": 16
        },
        "cold64": {
          "agreement": 0.3125,
          "n": 16
        },
        "warm64": {
          "agreement": 0.25,
          "n": 16
        }
      },
      "cold16_minus_cold64_abs_error_mean": 0,
      "cold64_minus_warm64_abs_error_mean": 26.4375,
      "mae": {
        "cold16": {
          "mean": 65.5,
          "n": 16,
          "signed_mean": 29
        },
        "cold64": {
          "mean": 65.5,
          "n": 16,
          "signed_mean": 29
        },
        "stored_old": {
          "mean": 39.0625,
          "n": 16,
          "signed_mean": -5.6875
        },
        "warm64": {
          "mean": 39.0625,
          "n": 16,
          "signed_mean": -5.6875
        }
      },
      "paired_all_three_numeric_n": 16,
      "roots": 16,
      "sign_agreement": {
        "cold16": {
          "agreement": 0.875,
          "n": 16
        },
        "cold64": {
          "agreement": 0.875,
          "n": 16
        },
        "warm64": {
          "agreement": 1,
          "n": 16
        }
      },
      "stored_old_minus_warm64_abs_error_mean": 0,
      "strata": {
        "hard|10000": 4,
        "hard|20000": 4,
        "random|10000": 4,
        "random|20000": 4
      }
    },
    "exact_context": {
      "bestmove_agreement": {
        "cold16": {
          "agreement": 0.3125,
          "n": 16
        },
        "cold64": {
          "agreement": 0.3125,
          "n": 16
        },
        "warm64": {
          "agreement": 0.25,
          "n": 16
        }
      },
      "cold16_minus_cold64_abs_error_mean": 0,
      "cold64_minus_warm64_abs_error_mean": 26.4375,
      "mae": {
        "cold16": {
          "mean": 65.5,
          "n": 16,
          "signed_mean": 29
        },
        "cold64": {
          "mean": 65.5,
          "n": 16,
          "signed_mean": 29
        },
        "stored_old": {
          "mean": 39.0625,
          "n": 16,
          "signed_mean": -5.6875
        },
        "warm64": {
          "mean": 39.0625,
          "n": 16,
          "signed_mean": -5.6875
        }
      },
      "paired_all_three_numeric_n": 16,
      "roots": 16,
      "sign_agreement": {
        "cold16": {
          "agreement": 0.875,
          "n": 16
        },
        "cold64": {
          "agreement": 0.875,
          "n": 16
        },
        "warm64": {
          "agreement": 1,
          "n": 16
        }
      },
      "stored_old_minus_warm64_abs_error_mean": 0,
      "strata": {
        "hard|10000": 4,
        "hard|20000": 4,
        "random|10000": 4,
        "random|20000": 4
      }
    },
    "mismatched_context": {
      "bestmove_agreement": {},
      "cold16_minus_cold64_abs_error_mean": null,
      "cold64_minus_warm64_abs_error_mean": null,
      "mae": {},
      "paired_all_three_numeric_n": 0,
      "roots": 0,
      "sign_agreement": {},
      "stored_old_minus_warm64_abs_error_mean": null,
      "strata": {}
    }
  }
}
{
  "cold16_exact": 16,
  "combined_eval_keys": 47299,
  "combined_keys_sha": "56d0265687e8ac771288b3072bc4f21eac3d973f17a0ac69d0a02c168312a61f",
  "conditional_plus_one": 1,
  "error_count": 0,
  "errors": [],
  "first_mismatch": {},
  "full_sequence_parity": 16,
  "historical_field_matches": {
    "aligned": 778,
    "all_fields_exact": 778,
    "completed_depth": 778,
    "cp": 778,
    "nodes": 778,
    "uci": 778
  },
  "historical_queries": 778,
  "ledger_nodes": 12280001,
  "native_nodes": 12280001,
  "new_keys_vs_depth": 18476,
  "queries": 810,
  "raw_files": {
    "worker-4.jsonl": "96a5b1da07f7beba96d389eb05aa11d0313af2a86a29e7879b534fba32ffb48b",
    "worker-4.raw": "d09d4d8dc7c4e917850feb3fa91b757eae664ac9d7dea65de1e19b22ef32e760",
    "worker-5.jsonl": "8b7ecb5bf6124e9c617bbfa58179cda25ab7828cb26eaf78f0b80a3a39fbb8ef",
    "worker-5.raw": "33732f8896a5108effac29373a48dd58647820d10221602b972da6d4dca638e2"
  },
  "replay_keys": 21341,
  "replay_keys_sha": "e403508ad94dbe57b8a3f7266a08d7f99dd9a5c6b19a8ef3b9e705745501b7ac",
  "result_sha": "bd217a78d92a7b555ecac0a5530a528a9b582bbe48139fd6f2a9417fdb4d97be",
  "status": "COMPLETE_CLEAN_EVAL_ONLY",
  "subsets": {
    "all_descriptive": {
      "cold16_minus_cold64_abs_error_mean": 0,
      "cold64_minus_warm64_abs_error_mean": 26.4375,
      "mae": {
        "cold16": {
          "mean": 65.5,
          "n": 16
        },
        "cold64": {
          "mean": 65.5,
          "n": 16
        },
        "stored_old": {
          "mean": 39.0625,
          "n": 16
        },
        "warm64": {
          "mean": 39.0625,
          "n": 16
        }
      },
      "paired_all_three_numeric_n": 16,
      "roots": 16,
      "stored_old_minus_warm64_abs_error_mean": 0
    },
    "exact_context": {
      "cold16_minus_cold64_abs_error_mean": 0,
      "cold64_minus_warm64_abs_error_mean": 26.4375,
      "mae": {
        "cold16": {
          "mean": 65.5,
          "n": 16
        },
        "cold64": {
          "mean": 65.5,
          "n": 16
        },
        "stored_old": {
          "mean": 39.0625,
          "n": 16
        },
        "warm64": {
          "mean": 39.0625,
          "n": 16
        }
      },
      "paired_all_three_numeric_n": 16,
      "roots": 16,
      "stored_old_minus_warm64_abs_error_mean": 0
    },
    "mismatched_context": {
      "cold16_minus_cold64_abs_error_mean": null,
      "cold64_minus_warm64_abs_error_mean": null,
      "mae": {},
      "paired_all_three_numeric_n": 0,
      "roots": 0,
      "stored_old_minus_warm64_abs_error_mean": null
    }
  },
  "terminal_sha": "5ee26f60227ee3bc70a89fd58b4deb365b7bd7cc7525f4e4e383c6aad44310e4",
  "wall_seconds": 20.358755397006462,
  "whole_source_gid_sha": "64ecac2035e9db8cd77073bcd2427eece53e7a348ab0a96b82611bae74ac32d0"
}
fb851377cb64c143d8dc1af33a357513bc92136f9a09e1724b197c670008aa13  blackthink-audit/ram72/night/g4-h40-warm-replay-20261230/run.log
7.7M	blackthink-audit/ram72/night/g4-h40-warm-replay-20261230

```
