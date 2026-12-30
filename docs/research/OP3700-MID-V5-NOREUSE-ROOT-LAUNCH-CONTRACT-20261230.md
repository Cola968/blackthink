# MID V5 no-reuse isolated prospective variant
Private code-only; not deployed. Source inventory manifest commit 5d9684b460eaa9e5bc2bb4fbc0c323e76baa47d5; files under tools/ram72/night/claimsafe-mid-noreuse-v5/.

| File | SHA256 |
|---|---|
| mid_v5_common.py | 02e9b64efe2f7ecd9853ead6432d98700c6c5216c491cf2332fb76ce8b3225d7 |
| produce_mid_v5.py | f40fd4fe0a2404f1aa48221abee86ba552472bc187e13457d065e41d50f6e647 |
| controller_mid_v5.py | 369992cea678e691581ed8f4058187893315886ed04f5b1b8499418d816f665f |
| test_mid_v5.py | 114126f680a3226167db11138839d987a5c96363abf31e2484c68a9fbaaac63a |
| archive_mid_v5_wave.py | b1a20efaa5561a353366105da100e6a95f7287b9855ffd02f1e4b53695ca12cb |
| inspect_mid_v5_recovery.py | 9c35abfae8ef97010b14a4d4ddcac125ad3ac22d7ded09ab75544b479cbbaf59 |

Actual CPU2 synthetic execution EXIT0: deterministic/disjoint allocation; verified suffix; held/unresolved; 20k reallocation; no wrap; duplicate/order/forged/partial journals; crash classification; SQLite precommit rollback and commit-marker atomicity; source uniqueness. Source syntax compiled in memory. No engine execution, filesystem writes, active DB access/migration, lock acquisition, gate alteration or production by child. No real smoke yet.

## Mandatory transition and isolation
The current legacy controller has NO externally safe boundary stop. Do not alter/kill it. Wait natural 01:00 CET, verify exact terminal receipt and log, no active workers, old lock released and actual DB seen/game totals, disk. **Before any V5 production invocation or schema addition, root must authorize after terminal, preserve an independently hash-verified SQLite backup/snapshot and all old status/gate/receipts, and obtain fresh exclusive root lease.** Old controller/source/gate remain untouched. V5 production adds two new tables (mid_v5_consumed and mid_v5_commits) to same existing dedup DB only AFTER terminal status, prior status exact SHA, root lease, root lock, quick_check, seen total checks. No change to existing seen/games table layouts. Smoke uses independent SQLite under fresh smoke-out only; never opens live DB.

Stage latest exact known union + whole source holds; validate every legal own full prefix from ply12, exclude protected path/root or held original source GID, ensure G3 hashes and unique GID/root/first16, fresh receipt binds latest known digest hash. Prior 2355 candidate pool is not final until rebind and smoke. Use actual immutable gate_v2 and underlying claimsafe modules. No foreign labels or training. Materialize only these files into NEW local variant directory; compute manifest SHA from exact bytes (do not hand edit).

Set:
```
B="$PWD/blackthink-audit/ram72/night"
V="$B/claimsafe-mid-noreuse-v5-20261230"
H="$B/handover-g3"
export PYTHONPATH="$PWD/blackthink-audit/.deps:$B:$B/claimsafe-v2"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
ulimit -s 65536
export RAM72_MID_POOL_DIR=<fresh re-bound pool path>
export RAM72_MID_POOL_RECEIPT_SHA=<exact receipt sha>
export RAM72_MID_VARIANT_SHA=<exact variant-manifest sha>
python -B "$V/test_mid_v5.py"
```
Gate CFG scope EVAL_ONLY for smoke (root creates separately, copy only scope), scope QUARANTINE_ONLY for actual production. Both gate SHA and base artifact identities verified. No automatic root lease creation.

## Root-only six-game EVAL smoke
Require two distinct allocated worker CPUs, optionally no verifier CPUs; controller process affinity union of both. Fresh scope lease exact JSON fields: status "ROOT_GRANT_MID_V5_NO_TRAINING", scope "EVAL_ONLY", gate_sha, stop_utc (timezone aware, within10h), pool_receipt_sha, variant_sha, worker_cpus [two distinct], verifier_cpus [], max_attempts_per_budget 3, max_seconds 45, gid_base and seed_base from unused reserved EVAL namespace, smoke_out absolute fresh directory. Pass exact lease SHA. Set stop_utc at least 3 minutes ahead to avoid lease deadline pressure; per worker max45s and timeout75s, both run simultaneously. Six distinct selected GIDs, three at each budget. No production lock or live DB.
```
taskset -c <cpuA,cpuB> python -B "$V/controller_mid_v5.py" --root "$H" --gate <EVAL gate> --gate-sha <sha> --lease <lease.json> --lease-sha <sha> --stop-utc <UTC ISO> --smoke-out <fresh absolute out>
```
PASS only exactly3 attempted each and nonzero retained both; otherwise inconclusive. Protect all actual smoke prefix/search trajectory keys and whole source GIDs; additionally hold every reserved source if abnormal or unknown. Root independently verify raw receipts/worker empty and add EVAL-only union, rebuild/filter/rebind pool, then fresh production gate and fresh lease. Smoke artifacts remain EVAL_ONLY. Existing holdout deficiencies remain.

## Production root lease and command
Fresh scope lease exact required fields: status "ROOT_GRANT_MID_V5_NO_TRAINING", scope "QUARANTINE_ONLY", gate_sha, stop_utc, pool_receipt_sha, variant_sha, worker_cpus [three], verifier_cpus [one or more disjoint], prior_status_sha (actual legacy or V5 clean terminal status hash), next_wave (exact next unused wave), boundary_stop_file absolute new path directly within root. Root ensures aggregate affinity available and other lease exclusion; production worker capacities 256 (10k),160 (20k) per wave. Must have 3GiB disk reserve before start and every wave, plus enough reserve for backup. No unknown prior status; only DEADLINE_COMPLETE, POOL_EXHAUSTED_COMPLETE, BOUNDARY_STOP_COMPLETE accepted. No auto resume WAVE_RUNNING.
```
taskset -c <workers+verifier CPUs> python -B "$V/controller_mid_v5.py" --root "$H" --gate <final quarantine gate> --gate-sha <sha> --lease <fresh root lease> --lease-sha <sha> --stop-utc <UTC ISO>
```
If root later wants graceful boundary stop, write exact JSON to pinned boundary_stop_file atomically: {"lease_sha256":"<actual lease SHA>","action":"STOP_AFTER_WAVE"}. No signals. Controller checks before every new wave, after durable previous status. Never wraps. When 10k has insufficient roots, available worker slots get disjoint remaining20k roots; if all exhausted stops cleanly. Per-budget source identity persists in additive DB table with unique(GID) and unique(orbit) for each budget. Whole completed/held/unresolved START consumed; verified never-started suffix remains available; no auto retry. Cross-budget same root permitted by design, global exact feature dedup unchanged. Stage verified receipt includes exact plan SHA, worker journal hashes, reserved/attempted/unstarted counts, unique coverage by budget and source GIDs. All data remain quarantine.

## Crash and worker failure policy
Full plan fsynced before any worker; START fsynced before every query; raw complete trajectory then finish fsynced; receipt only after engine context closed. Worker engine in timeout/worker process group; run waits bounded processes, records group-empty proof and exact codes. Any abnormal worker/partial launch, forged receipt, surviving group, missing proof or stage ambiguity => no publication, controller stops with WAVE_RUNNING and entire reservation held until independent root recovery. No automatic restart, no automatic retry. Stage created fresh; DB transaction inserts games/seen/consumed plus exact marker plan SHA, staged receipt SHA and intended WAVE_COMPLETE status, then commits. Only after commit marker readback publish staged directory and fsync parent; then durable status. SQLite marker and rows atomic, filesystem publication not atomic with DB; intentional root-only reconciliation required.
Read-only inspect: `python -B "$V/inspect_mid_v5_recovery.py" --root "$H" --wave <id>`. Does not lock, write or signal; run only after independent root process/lease check. With marker, exactly one stage/public, clean worker proofs, DB row total, BTD/worker/raw journal hashes, outputs root_recoverable_marker_status. Root may publish verified staged directory and exact status only after independently verifying all proof and holding exclusive lock. No marker + stage: preserve uncommitted stage, no publication; whole plan remains held; root must explicitly tombstone full reservations before any restart. Unknown/partial => hold all/no restart. No old skip helper use, no blind replay. A crash before status but after folder creation also blocks due existing next folder. Never claim training clearance.
Archive each completed wave privately with `python -B "$V/archive_mid_v5_wave.py" --wave-dir "$H/runs/wave-<id>" --receipt-sha <verified receipt SHA> --out <new private zip>`; root verifies full original hashes and CRC before upload. This is separate from original legacy archive utility (which requires fixed three workers/old hashes).

The six-game smoke is a protocol test only, not a prediction of Elo or future data quantity. Actual V5 controller is still unexecuted against real engine or live DB. Root review required before activation; no training or Champion promotion.
