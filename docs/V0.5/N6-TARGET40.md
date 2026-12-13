# Experimental targeted deep-label profile (target40)

Only for the separate fresh targeted source. Do not change the already-running
broad pilot or reuse its root. The driver preselects endgames, material surplus
and king proximity pressure (a superset of the downstream geometry proxies).
Candidate sampled positions not in check receive the full existing 40k
node-budget search; other game moves use spike-narrow and NEVER emit records.
Remaining score and quiet-move filters are unchanged. Final labels include
actual game outcome and the 40k-search score, not a shallow substitute.
The original warm40/spike-narrow/spike-predict paths are unchanged.

Each native trajectory records target_deep_searches/target_deep_rows; the
wrapper rejects inconsistent counts. Raw block scan, independent legal replay,
key exclusions, exact dedup and weighted target selector remain mandatory.
These counters are assertions from the native driver, not an independent proof
of score correctness. The existing independent replay verifies legal trajectories
and WDL/record identity, not individual evaluation depths. No production strength
claim. Category proxies are not objectively proven defensive moves.

## Preliminary Linux smoke only (16 games/profile, archived N3 H512 net,
same seed/openings, four single-thread workers)
| Profile | Total nodes | Eligible train rows | Wall throughput, eligible rows/s |
|---|---:|---:|---:|
| warm40 | 78,566,207 | 504 | ~32 |
| target40 | 50,764,629 | 474 | ~58 |

35.4% fewer total nodes, 6% fewer eligible rows, ~31% fewer nodes per eligible
row (~1.46x node-efficiency), ~1.8x small-sample wall-throughput. This is not
a Ryzen measurement. Games diverge after different search budgets, and 16 games
are insufficient for strength or category-generalization conclusions. The initial
16 games lacked validation rows, so no complete pack is inferred from that sample.
Unchanged spike-predict path exactly matched old engine's 16-game smoke prefix
(BTD record bytes and trajectory log bytes). New binary hash is different.

## Use after broad pilot / CPU release

Build the new native executable from this branch. Verify identical search,
evaluation code, options and frozen net to the broad campaign, and obtain its
SHA. This patch changes the selfplay driver and data tools only, not search or
NNUE. Never swap binary in an existing raw root. Fresh seed (e.g. 991), profile
target40 and --deep-percent 0:

```powershell
python tools/n6_scale100.py run --engine PATH/bt_selfplay_target40.exe --net PATH/frozen-teacher.bnn --root PATH/n6-target40-raw --profile target40 --deep-percent 0 --seed 991 --workers 12 --hash MATCHING_HASH --block-games 64 --raw-train-target 30000 --execute --exclusive-cpu-confirmed --owner-approved-datagen --experimental-profile-confirmed
```

Include the exact same --teacher-param switches as broad. Measure eligible
unique row yield with replay+pack and n6_fresh_target.py, then extend the
same target40 root to fill ~850k eligible train / 90k val. When selecting,
pass --verified-target-engine-sha NEW_NATIVE_SHA only after confirming the
driver-only binary difference; the old broad binary can remain unchanged.
Teacher net/params/hash still must match. The mixed pack records both binary
hashes, and exact dedup gives 750k final targeted rows. Do not use any evaluation
suite positions, do not train on the target source alone, and do not release.
