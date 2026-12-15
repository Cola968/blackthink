# N6 H512 Scratch 25M: authenticated manifest and teacher receipt
2026-12-15. Supersedes only the missing/wrong-manifest section of the prior checkpoint report.
Independent read-only audit; no training, engine candidate, release, or Lichess change.

## Authentic manifest
Original byte SHA256 d98ff8ffc709a694f76441ad072941676abcbee8fa02f97d62c9fc0036c9b02f exactly equals the checkpoint/config/exported H512 provenance. No separate logical digest explanation is necessary. Internal declared counts reconcile: 25,108,039 train and 2,849,078 val, 29 shards (26+3) with unique names and hashes, 5,664 distinct consecutive referenced block receipts; 1,024,662 duplicate records removed, 29 exclusion hits. Declared payload 894,627,744 bytes. Underlying bytes and raw block receipts have not been independently checked, so this is not a data QC pass.

The status is quarantine-not-training-approved, release_approved=false. In inspected historical source 706f2d9450c803a3f8358134b798df51592fafe1, tools/n6_scale100.py lines 242-246 unconditionally writes these flags when creating a pack. Lines 250-279 say the training plan requires independent replay/data QC and owner approval; lines 339-342 expose planned WDL weights 0/.15, while actual scratch trained with .25. This discrepancy is a hypothesis/review item, not proof of an unauthorized run or defective labels; approvals may be recorded separately and exact scratch script revision is not yet pinned. Request independent QC report and original campaign.json, SHA256 b74962f8c5500ee17b30dadb395b1f3dc2a65ad5d7eb76c00abaf780ef782720.

## Teacher
Teacher receipt SHA256 016b550a304b21b96b653bd1fcb659680c4a10c8d9e4ca79496dc8501b21d1a9. Net SHA256 matches actual C_R2 H256 bytes, 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5. Reported 449 game pairs, LLR 2.9473703798467508, H1 accepted (PASS), noninferiority scope. Match evidence is not individual teacher-label accuracy or original campaign binding. Native generation executable differs from matched-engine executable (both hashes in metadata); receipt claims it was independently qualified, underlying qualification logs unavailable.

192 additional controlled child-root queries in locally instrumented RC1-family C++ search (GCC 14.2 -O3 -march=native -pthread, Linux, one thread, all optional diagnostic guards off), actual H256 network, cold 16 MiB hash, search flags CorrHist=0 GuardKingPressure=0 IIR=0 Singular=0 TM07=1 ThreatLMR=1 ThreatOrdering=1, minimal parent-key history, zero move overhead. Compared same 24 official discordant pairs as earlier default 128 MiB proxy. No original native binary, generation profile, warm game TT, Syzygy implementation, full game context or stored original training labels. Thus not a reconstruction of actual training labels.

| Budget | H512-only 15 good/wrong/tie | median good-bad cp | H256-only 9 good/wrong/tie |
|---|---:|---:|---:|
| 7k | 12/3/0 | 24 | 2/7/0 |
| 20k | 15/0/0 | 40 | 4/4/1 |
| 40k | 13/1/1 | 38 | 6/3/0 |
| 100k | 13/1/1 | 44 | 4/5/0 |

Confirms earlier default settings result at 20k. In all seven H512 checkpoint wrong static pairs, 20k proxy ranks reference above error; nevertheless teacher on some budgets fails, and these selected cases are not a representative sample. The 20k proxy median sigmoid probability difference .022155; a hypothetical opposing half-point of WDL at lambda=.25 reverses all 15 pair gaps. At 40k it reverses all 13 correct gaps under that counterfactual. Real pack WDL is unknown. The native campaign uses per-game warm search and depending on profile only selected positions enter the data (selfplay_main.cpp at 706f2d9 lines 252-283), unlike this probe.

## Decision and handoff
No further tree tuning or scratch retraining based on this evidence alone. Retain running non-regression SPRT unchanged. Primary next measurement: full pack actual score vs game outcome conflicts and comparison of both networks on identical actual records. Updated scanner hashes all 29 shards and counts objective sign reversals at all five lambda values for EVERY record using bounded memory score/WDL histograms, alongside the 4096-row-per-split model fit sample and exact/mirrored key lookups. Numerical equivalence validated against direct calculation over 5013 random/edge labels, campaign mismatch tests and synthetic real-network end-to-end scan. Need final real pack report; no 25M upload necessary.

Optional original campaign.json + receipt inputs verify chain and exact configuration equality. Mismatch returned explicitly; not proof of label quality even if all match. Command from this branch in separate worktree after SPRT/owner CPU handoff:
```powershell
python tools/n6_training_pack_audit.py --pack "ACTUAL_25M_PACK" --h512 "H512_BNN" --h256 "C_R2_BNN" --suite diagnostics/n6-eval-role/suite.tsv --teacher-probe diagnostics/n6-training-pipeline/teacher-receipt-replay.tsv --sample-rows 4096 --summary-only --campaign "ORIGINAL_CAMPAIGN_JSON" --teacher-receipt "TEACHER_RECEIPT_JSON" --out actual-25m-pack-audit.json
```
Add --holdout-csv if known. Send only JSON audit, campaign.json and independent QC report. Omit the paired campaign flags if original campaign not found yet. No original shards, private host paths or model weights committed. Use controlled lambda=0 vs .25 training only once audit and user-approved new human-game-data policy are reconciled; do not train on any test cases.
