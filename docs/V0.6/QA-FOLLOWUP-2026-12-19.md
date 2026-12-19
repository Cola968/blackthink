# v0.6 QA follow-up — 2026-12-19 13:57 Europe/Berlin

Reviewed branch: `codex/n6-v06-qa-integration-20261219` at `3f10fe4881d82400736a4f8287d9d728855d5387`.
Resource-manager source: `claude/n6-resource-mgr` at `784ce433ee5564db23a0e2848ffd03ea415b737f`.

## Independent code reviews

### Release packager

An independent CPU-light review found no additional concrete lifecycle/UCI/fail-closed defect in `tools/n6_release_package.py` after the child-reaping changes. The implementation waits for `bestmove` before sending `quit`, cleans up on timeout/EOF/write failure, waits after kill, and exits before creating the archive if a required gate is false.

This is a static review. Actual Windows process/UCI behavior, package generation, and failure injection against a built engine remain **NOT RUN**.

### Resource manager

A separate static review confirmed these unresolved risks in `tools/n6_leases.py`:

1. The `.mx` lock may be stolen based on age while the holder is paused; the old owner can subsequently unlink the successor's lock.
2. WinAPI PID liveness checks do not define all ctypes signatures or validate all return statuses, so PID classification can be unreliable.
3. Lease names use only `kind.pid`; a same-process nested acquisition of the same kind overwrites the earlier lease, and either release can free it prematurely.
4. Lease teardown signals the heartbeat thread but does not join it before deleting the lease; an in-flight heartbeat can recreate a released lease.
5. Negative unit counts are accepted and can undermine capacity accounting.

No source was modified, no lease was acquired, and no manager tests or processes were run. These are deployment-readiness risks for the manager, not defects introduced into the v0.6 release candidate.

## Resources and next admissible work

The bounded request `CODEX-20261219-1253-A11W-QA` still has no explicit safe-stage ACK or exclusive-window grant in the shared coordination record. A read-only local process snapshot contains engine and Python processes, but ownership/stage could not be established. No build, CTest, benchmark, match, training, or process control was performed by this review.

After a written window (maximum two threads, no GPU, one time-control queue), the first work remains the serial v0.6 Windows build and functional gate sequence. Do not start a match or benchmark in the same window unless it is explicitly included in that grant.

## Coordination write attempt

An authorized append-only update to the shared coordinator was attempted after fetching its then-current version, but the automatic approval review rejected the write, stating that replacing the shared file risked losing newer ACK/resource state. I did not retry through another write path. This follow-up is recorded on the Codex QA branch; the shared coordinator remains unchanged.
