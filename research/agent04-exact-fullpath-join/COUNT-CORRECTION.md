# GEN17 exact report-backed metadata count correction

25 Dec 2026 campaign, independently agreed by AG04/05/07: all 432 REPORT.json worker filename sets match actual directory listing; 3×4 +135×6 +294×8 =3,174 report-backed worker files. All 435 shard directories contain 3,198 worker files including 24 workers in three explicitly reportless partial shards. Reported attempts 528,440 and complete 184,819 unchanged. Complete references 432×3+3,174=4,470; partial 27 raw/jobs +4 nonpath=31; exact combined 4,501. No archived worker/complete rows read or replayed; no actual raw SHA revalidation, labels, generation, or authorization. Reproduce from workspace root with `python -B day25-expansion/agent04-fullpath-join/verify_report_counts.py`.

Only code change is NATIVE_SCOPE worker count 3198→3174 and mandatory dependent source digest pins. No change to strict exact partition identities, mismatch rejection, native semantics, missing-path policy, or original source contract. The standalone gate still rejects additional reportless paths; partition-aware sibling still requires both exact typed scoped receipts and independent review. Earlier dated receipts remain historical predecessor evidence, not actual execution authorization.

Successor SHA256:
- pathjoin_stream.py: 2e0cd349df2dee0946bf1fc271b33e9e5901278b35c5d0be7c833778a8e509e2
- partial_pathjoin.py: a16fbbf125e3775da1acb5686f9ca5f6dec8254a01eed37d5dc11131b1a5d742
- partitioned_complete.py: 351d83b4ef6729223175b47a876ef97372cc2fb7453b2ceec2ff032db28208ee
- partition_union.py unchanged: 97a8d2ea3218c50972cdeeba8bc2db20bd4adbbb09fcfa881925f6814c160131

Actual rerun, one CPU, synthetic only: `test_stream.py` 1+10/10; `test_hardening.py` 2+23/23; `test_partial.py` 1+20/20; `test_partitioned.py` 3+30/30. Total 7 positive +83 negative checks, exit 0. No production lease or clearance granted.
