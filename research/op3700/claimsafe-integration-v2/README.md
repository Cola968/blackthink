# OP3700 claim-safe V2 isolated integration

Status: verified EVAL_ONLY smoke, **not switched on**. Preserve V1 source and live
controller. V2 holds all decisive games in which eventual loser could legally
claim a draw; neither optional claim type is treated as mandatory and natural
decisive WDL remains unchanged. Every attempted complete or interrupted searched
trajectory is logged with full history, claim witness, raw terminal result, and
policy status. Held/unresolved contribute no games/seen inserts or BTD rows.
Prefix rejection is independently reproduced from the seed. No training clearance.

Actual smoke (same frozen G3-E04 and V1 gate artifacts): 43 attempts, 40 eligible,
2 hold (known claim-positive source seeds), 1 deadline unresolved. 1,651 raw
selected candidates, 1,451 eligible, 1,411 EVAL_ONLY BTD rows after 40 dedup.
4.39 s verification. All 8 tamper tests rejected and rolled back. See report.json.
All 5,726 trajectory keys are EVAL_ONLY and must be merged into protection
before any V2 production. The smoke DB is isolated and must never be copied into
the production dedup database.

To deploy only at a clean V1 deadline, independently verify/backup the prior
state, DB and receipts and finish updated known-protection union (including all
smoke keys). Prepare a new immutable *base* V1 gate with the expanded digest
union and an explicitly pinned derived V2 gate in the same handover root.
Preserve existing authorization; use scope QUARANTINE_ONLY, schema
RAM72_G3_CLAIMSAFE_GATE_V2, base_gate path/SHA, and sources map exactly
gate_v2.SOURCES. Do not edit any pinned source in place. V2 checks each source
and base artifact hash. Lock prevents simultaneous controllers; requires
existing WAVE_COMPLETE/DEADLINE_COMPLETE status, reuses production DB, continues
wave leases, preserves 3GiB reserve, no main or training. Per-wave receipts
use RAM72_CLAIMSAFE_VERIFIED_V2, with worker counts and all-trajectories hash.
Legacy audit/recovery scripts must not be used blindly on V2 (new schema).
In the event of interruption, WAVE_RUNNING forbids blind restart; raw records
remain, compare DB transaction and receipt inventory before recovery. V2
full independent claim replay is more expensive than V1; actual throughput
after switchover must be measured, not inferred from smoke rate.

Example (root provides actual pinned paths/hashes):
```bash
export PYTHONPATH="$PWD/claimsafe-v2:$PWD:$(realpath ../../.deps)"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
ulimit -s 65536
python -B claimsafe-v2/controller_v2.py --root handover-g3 --gate handover-g3/NEW-V2.json --gate-sha256 EXACT --stop-utc ISO_TIMESTAMP --workers 6
```
