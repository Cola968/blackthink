# Resource manager — independent static review and test plan

**Reviewed commit:** `claude/n6-resource-mgr@784ce433ee5564db23a0e2848ffd03ea415b737f`  
**Date:** 2026-12-19  
**Scope:** source/tests/runbook review only; no lease acquisition, no process termination, no test execution.

## Findings and minimal fixes

| Priority | Finding | Minimal safe direction | Regression test |
|---|---|---|---|
| P0 | `_Mutex` steals an `.mx` lock based only on age and the previous owner can later unlink the replacement lock. A paused process can therefore overlap a successor inside the critical section. | Use an OS-backed lock whose lifetime is the open handle. If file metadata remains, include a unique owner token and only release/remove a lock after confirming the token still matches; age alone must never authorize stealing. | Barrier-controlled two-process test: pause owner A after acquisition beyond stale threshold, attempt B, then release A; assert only one holder and that A cannot unlink B's lock. |
| P0 | PID liveness uses WinAPI through `ctypes` without complete signatures/status checks. Failed calls can be confused with dead PIDs. | Define `argtypes`/`restype` for every WinAPI call; classify only explicit success/exit states. Treat access denied or API error as unknown/live for reaping purposes. | Mock each return/error path; assert only explicit `STILL_ACTIVE`/confirmed-exited results permit the corresponding decision, and unknown does not remove a lease. |
| P0 | Lease path `kind.pid.json` lets same-process, same-kind nested acquisitions overwrite one another; the first release can remove the second's active lease. | Give each acquisition a unique lease ID, or implement an explicit, tested reference-counted/reentrant contract. Release must address only the acquiring lease token. | Same PID acquires same kind twice, release outer then inner; verify no premature capacity release and no orphan file. |
| P0 | Lease teardown signals the heartbeat thread but does not join it before deleting the lease; an in-flight write may recreate the released lease. | Stop heartbeat, join it, verify termination, then delete under the manager's lock. Heartbeat must check the lease token still exists/current before writing. | Barrier inside heartbeat write: race `__exit__` with heartbeat, then assert thread has ended and lease remains absent after exit. |
| P1 | Negative `units` are accepted and can reduce accounted capacity. | Validate that units is a positive integer (reject booleans, zero and negatives) before any lease mutation. | Parameterized rejection test for `-1`, `0`, `True`, float and string; verify state unchanged. |

## Deployment decision

These are concrete static hazards in the manager branch, not observed live failures. Existing tests do not cover the cases above. The manager's runbook says it is prepared rather than deployed. Do not rely on it for exclusive CPU scheduling until the fixes and deterministic race tests pass on the owning branch.

This Codex review does not modify Claude's manager or run its tests. The current local process snapshot also contains active engine and Python processes without reliable ownership/stage classification; it is not a CPU handoff.
