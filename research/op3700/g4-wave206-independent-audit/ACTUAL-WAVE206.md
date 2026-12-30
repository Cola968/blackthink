# Wave206 independent own-generated M10/M20 audit — PASS known scope, quarantine only

First immutable production wave206, all three worker raw receipts exact, active gate+1187 pool source and final post-smoke exclusion verified, source row bytes traced to original two generator ledgers. Every natural or unresolved game independently replayed with full FIDE repetition/clock witnesses, exact random label selection reconstructed, exact BTD bytes and output order verified. No live DB/status access or engine search. All25,051 retained rows known/held/sealed safe; no prior final immutable V1/V2 retained overlap or new root-depth/pawn-source evaluation overlap. 58.67% M10 and60.73% M20 retained middle; combined59.18%. 217,193/h measured overall controller wall at415.223s, not guaranteed sustained. All 17 decisive-loser claim histories held and6 unresolved supply zero rows. 45 first omitted identities not attributable from final prior datasets, not unverified retained rows; historical live dedup DB not read. Known scope only; no training release or official strength claim.

Exact actual audit receipt SHA23458475c4ed7d9e589dfb14b6c4f3849b60132647855be7d54175f3e7ee9340 at blackthink-audit/ram72/night/g4-independent-wave206-20261230/receipt.json; source SHA c5c8e9e37f244df9254b144aa5739cb026960b98aab200d53d09e77dd81a6280. Exact original verified receipt e8e9e57a4c1787d46d04b150bef43ba3cd671f4b456d331064067a8382ce4ca9. Stable raw wave archived by root separately. No production modification.

```
{
  "attempts": 567,
  "budgets": {
    "10000": {
      "admitted_before_dedup": 23711,
      "end": 7764,
      "mid": 11020,
      "mid_fraction": 0.5866695059625213,
      "native_nodes": 634098179,
      "total": 18784,
      "wall_rate_per_hour": 162858.01112772909,
      "worker_core_hour_rate": 93918.32448522143
    },
    "20000": {
      "admitted_before_dedup": 7121,
      "end": 2461,
      "mid": 3806,
      "mid_fraction": 0.6073081219084091,
      "native_nodes": 357753852,
      "total": 6267,
      "wall_rate_per_hour": 54335.13392980612,
      "worker_core_hour_rate": 62667.05200174339
    }
  },
  "claim_witness_counts": {
    "FIFTY_CURRENT": 552,
    "FIFTY_PROSPECTIVE": 61,
    "THREEFOLD_CURRENT": 2322,
    "THREEFOLD_PROSPECTIVE": 1140
  },
  "counts": {
    "QUARANTINE-train-n10000-end.btd": 7615,
    "QUARANTINE-train-n10000-mid.btd": 10975,
    "QUARANTINE-train-n20000-end.btd": 2457,
    "QUARANTINE-train-n20000-mid.btd": 3768,
    "QUARANTINE-val-n10000-end.btd": 149,
    "QUARANTINE-val-n10000-mid.btd": 45,
    "QUARANTINE-val-n20000-end.btd": 4,
    "QUARANTINE-val-n20000-mid.btd": 38
  },
  "distinct_source_prefixes_used": 447,
  "first_omitted": 453,
  "first_omitted_matching_prior_immutable_retained": 408,
  "first_omitted_unexplained_by_final_prior_retained": 45,
  "gate_sha": "3c37b7a1c4e9a2d124ddcb50fcd6ffafbc8f77fa17f8475dd254258913f6a65d",
  "held_source_ids": 2811,
  "known_or_sealed_retained_overlap": 0,
  "limitations": "No live database read; historical omitted first identities not present in final V1/V2 may reflect prior DB quarantined/removed rows and are not independently attributable. Verify exact row provenance, legal history / claim and selection; worker receipt telemetry not per-search raw UCI proof. Known scope only; new research exclusions frozen after gate require final supplemental removal if hit.",
  "new_research_keys_sha": "3e1babae9537b45e7109933c20a594386a642afb10c12c8a01fee4a4b7b48d67",
  "new_research_overlap": 0,
  "new_research_overlap_counts": {},
  "new_research_overlap_file_sha": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "policy_counts": {
    "HELD_AMBIGUOUS": 17,
    "NATURAL_ELIGIBLE": 544,
    "UNRESOLVED_REJECT": 6,
    "admitted_candidates": 30832,
    "dedup": 5781,
    "misaligned": 370,
    "protected_rejected": 2547,
    "raw_candidates": 33097
  },
  "pool_receipt_sha": "9d5d92eacf9a0a2c8aeb92ecb67bbe39c80b6ad9f4589ef0aa023b50322830de",
  "pool_rows": 1187,
  "prior_v1_retained_overlap": 0,
  "prior_v2_retained_overlap": 0,
  "retained_rows": 25051,
  "sealed_keys": 139312,
  "source_sha": "c5c8e9e37f244df9254b144aa5739cb026960b98aab200d53d09e77dd81a6280",
  "stats": {
    "claim_events": 3786,
    "games_with_claim": 317,
    "native_nodes": 991852031,
    "natural_games": 561,
    "prefix_plies": 10142,
    "search_plies": 82234,
    "searched_end": 25409,
    "searched_known_path": 4106,
    "searched_mid": 48855,
    "searched_opening": 7970,
    "searched_sealed_path": 391
  },
  "status": "INDEPENDENT_WAVE206_VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING",
  "verified_receipt_sha": "e8e9e57a4c1787d46d04b150bef43ba3cd671f4b456d331064067a8382ce4ca9",
  "wall_seconds": 15.852121016003366,
  "wave": 206,
  "within_wave_later_duplicate_candidates": 5328,
  "worker_results": [
    {
      "attempts": 226,
      "budget": 10000,
      "controller_retained": 10319,
      "counts": {
        "HELD_AMBIGUOUS": 3,
        "NATURAL_ELIGIBLE": 220,
        "UNRESOLVED_REJECT": 3,
        "admitted_candidates": 12246,
        "misaligned": 142,
        "protected_rejected": 981,
        "raw_candidates": 12895
      },
      "native_nodes": 315914379,
      "raw_admitted": 12246,
      "wall_seconds": 360.0059614399943,
      "worker": "worker-0"
    },
    {
      "attempts": 220,
      "budget": 10000,
      "controller_retained": 8465,
      "counts": {
        "HELD_AMBIGUOUS": 10,
        "NATURAL_ELIGIBLE": 208,
        "UNRESOLVED_REJECT": 2,
        "admitted_candidates": 11465,
        "misaligned": 165,
        "protected_rejected": 1209,
        "raw_candidates": 12753
      },
      "native_nodes": 318183800,
      "raw_admitted": 11465,
      "wall_seconds": 360.00688345100207,
      "worker": "worker-1"
    },
    {
      "attempts": 121,
      "budget": 20000,
      "controller_retained": 6267,
      "counts": {
        "HELD_AMBIGUOUS": 4,
        "NATURAL_ELIGIBLE": 116,
        "UNRESOLVED_REJECT": 1,
        "admitted_candidates": 7121,
        "misaligned": 63,
        "protected_rejected": 357,
        "raw_candidates": 7449
      },
      "native_nodes": 357753852,
      "raw_admitted": 7121,
      "wall_seconds": 360.01693520499975,
      "worker": "worker-2"
    }
  ]
}
a4ccae47e7916089268fd309af94be0e1afd424b18dcbeebdf4af9f91b417110  blackthink-audit/ram72/night/g4-independent-wave206-20261230.log

```
