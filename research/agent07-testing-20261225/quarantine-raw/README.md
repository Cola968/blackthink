# Independent AG07 Stage-A raw quarantine terminal verifier (code and synthetic only)

This is not a source launch, a selection/label release, or a full-history join. It independently reconstructs Stage A's known-only exclusions, immutable attempted raw histories, source job seed ordering and telemetry; unindexed historical raw membership is explicitly not claimed before the separate all-scope exact join. The original, stronger pre-generation membership contract remains BLOCKed. The exact prospective partial scope is now separately bound to the pinned AG04 complete/partial metadata partition and root draft policy. Only six exact absent REPORT/games-complete paths are exempted; all 27 extant raw/known-prefix files and four empty stderr support files must be present in frozen inventory. An independent legal opening replay of all 7,200 planned job prefixes (82,800 legal plies, 18,000 suffix occurrences) must equal the actual prereg prior-plan proof, and every prefix key is conservatively included in known exclusion before opening generation/replay. No worker missing-count inference or full historical replay is claimed. Missing actual inventory, policy or review remains a strict block.

Exact future producer terminal receipt: Stage A AG05_DIFF_QUARANTINE_RAW_REPORT_V1 fields match actual RAW-REPORT.json plus files sorted root-relative {path,sha256,bytes} for the exact raw output directory; producer_reconstruction=false, independent_replay=false. All 188 raw gzip batches, CONTRACT, JOBS, PRIOR-KNOWN-MANIFEST, RAW-REPORT and one to eight generation lease snapshots. No selection artifacts. The independently reviewed source outputs and producer receipt must remain immutable.

Exact separate coordinator terminal verification lease (JSON object):
    {
      "schema":"AG07_QUARANTINE_RAW_TERMINAL_VERIFICATION_LEASE_V1",
      "source_run":"AG05-V3-DIFF-QUARANTINE-DEVREF-20261225",
      "producer_terminal_receipt_sha256":"<actual producer receipt SHA256>",
      "raw_report_sha256":"<actual RAW-REPORT.json SHA256>",
      "producer_exit":0,
      "no_active_source_process":true,
      "exclusive_verify_lease":"<actual root separate verifier lease>"
    }

Only after actual terminal and exclusive root lease, the future invocation (not run):
    PYTHONPATH=gen17-night/deps OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 timeout --signal=TERM --kill-after=20s 5400 python -B day25-expansion/agent07-v3-verify/quarantine-raw/verify_quarantine_raw.py --root . --producer-terminal ACTUAL-PRODUCER-TERMINAL.json --terminal-receipt ACTUAL-COORDINATOR-TERMINAL-VERIFIER-LEASE.json --binding-files ACTUAL-EXCLUSIVE-VERIFICATION-BINDING-FILES.json --receipt NEW-AG07-QUARANTINE-RAW-TERMINAL.json --lease EXACT-COORDINATOR-LEASE-ID

The binding-files document is a plain JSON mapping of these keys to root-relative immutable paths originally bound by SHA256 in actual source CONTRACT: r2_review, r2_receipt, r2_proof, normal_receipt, special_receipt, historical_inventory, historical_inventory_review, partial_scope_policy, concept_review, seed_reservation, static_review, known_plan, known_plan_review. All exact file hashes are checked, not self-issued. Source/independent terminal and leases must be separately authenticated by the coordinator. Verifier reads only, except a small temporary independent proof receipt and the final new exclusive output. Built-in 5400s deadline in addition to the external lease timeout.

The emitted schema is AG07_QUARANTINE_RAW_TERMINAL_V1, agent AG07, source_run, status QUARANTINE_RAW_REVIEW_PENDING, raw_contract_sha256/raw_report_sha256/jobs_sha256/prior_known_manifest_sha256; actual producer_terminal_receipt_sha256/coordinator_terminal_receipt_sha256; exact files list; attempts=6000/seed bounds, actual_nodes/actual_legal_plies/game_counts; independent_replay/full_legal_history_replay/known_prior_path_gate_replay/raw_paths_all_attempted_including_rejected_censored/no_selection/no_labels true; source_gate_approved/full_history_join_completed/global_historical_clearance/training_authorized false; verifier_sha256/exclusive_verification_lease. Join/selection/training never authorized.

Actual bounded synthetic tests: 10/10, including legal accepted/rejected/late-overlap classification, concrete terminal and short cap rejection, exact 24 seeded opening comparisons against producer test-only helper, immutable artifact set, generation lease scope, exact batch envelope/partial corruption canonical gzip, independent planned-prefix count/key proof and malformed seed/illegal prefixes, prospective policy semantics and typed path classifications. No actual historical replay, source data, label or training work.
