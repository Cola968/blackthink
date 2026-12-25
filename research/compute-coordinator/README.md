# Compute Coordinator (private branch, Ram is sole dispatcher)

`jobs.json` is the canonical single-writer job register. Claude posts evidence in #57, Ram incorporates it; do not edit the registry concurrently. No daemon, paid service or automatic machine launch.

1. Read latest branch head and job register. Look up actual machine state and free usage/budget; a stale job is still reserved. Run `python coordinator.py jobs.json` to validate and find stale reservations.
2. Before dispatch use `python coordinator.py jobs.json --check-start BT-... --receipt "actual evidence ..."`. This only validates eligibility; it does not authorize or start a provider. Commit a unique starting lease (run_id) with expected old blob SHA *before* launching. Then record verified run ID/config/receipt and progress. Existing inherited reported runs may have unknown IDs, but block their machine.
3. Never change active execution identity or reassign a machine until a genuine terminal receipt (exit code, stopped provider status or equivalent). `--previous previous.json` validates state transition. A failed or complete task is immutable in status; a justified variant gets a new ID.
4. Save checkpoint+SHA on private branch and use source revision/actual network and dataset hashes; no training on unapproved data, no denied upload or copy attempts. Never run two resource-consuming jobs on one machine; separate physical machine required for timing. T4s may be separate slots only after confirmed permission, session allocation and quota.
5. Result proof includes objective, config, stop evidence, logs, stats, artifact SHA and remote verification. No Elo addition; no promotion. Missing evidence remains missing. Record failures. All cost budgets zero. GitHub updates are conditional on current blob SHA, no force push. Failed write -> refetch and reconcile, no blind overwrite.

12 stdlib unit tests cover collisions, duplicate IDs, stale reservations, required receipts, training/transfer gates, cost, reassign/terminal rules and valid completion.
