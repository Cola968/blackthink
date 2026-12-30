# External watchdog v2: narrow independent-review corrections, no launch
Runner v2 (9af929a15b325fe96683dda8072fd6430ad7e2c45cad5a03a362a85c116454af) and strict audit V3 (6b001462da880246997b8dcec3ea545bd2381ee777cbd95422551cd4822070a5) byte unchanged; pre-result 200-pair source unchanged. No engine process, live production lock, actual CPU pressure sample, timed game or actual audit execution. Actual synthetic and exact source metadata PASS 0.830s pinned CPU7; five exact private source/log readbacks.
 
- watchdog_v2.py SHA f78a160bef3768826261c43fa4f7732df7997af383d9bd4690500cf9678e9049
- execute_audit_bound.py SHA 43ac2b978aa9904e0da041f31682fcd651f511ae8b4b3b2e9c0f0a00dd28d2fd
- verify_watchdog_v2.py SHA 61ee82706a74e63f2ecb378d00f44ec709d26ea66afa25939ea918bfa00015fd
- test_watchdog_synthetic_v2.py SHA ffaeb30bd7ed2ced70ea84b0aeaf5fdb2ac3343917bbdc482edce233e3367460
- watchdog-synthetic-v2.log SHA 018f37a70fcef3f19d1a1ca4c03617f5da8d86acd843c3d537add144cd342421
 
## Review blockers addressed
1. Exact independently bound V3 executor. Reads actual run setup/receipt plus every actual lane journal SHA **before and after** exact V3 invocation (only replay; no engine), checks receipt inventory consistency, exact source pins, exact command and output/log/receipt hashes. Separate bound execution receipt includes actual run and audit absolute paths, before/after pins and primary status; verifier independently recomputes from current actual raw run bytes and report, strict key and salvage key receipts. No prior unrelated complete audit can be substituted. Partial run still salvage, no score. Bound audit subprocess timeout600s; if replay exceeds it, primary withheld, root may only rerun immutable replay in fresh output with review, never restart games.
2. Linux PR_SET_CHILD_SUBREAPER before Popen, PR_GET verifies enabled; no preexisting direct children. Authenticated watchdog PID/start identity recorded, all adopted descendants whose PPID is verified watchdog are within sole runner subtree (kernel reparenting). Handles worker setsid orphan even if runner crashes before first poll; direct-child/known group exact PID/start tracking, pidfd exact signals, explicit waitpid on known adopted zombie after Popen runner reaped, no arbitrary kill. If unavailable, block prelaunch. Synthetic unseen adopted worker+child and PID reuse tested without spawning processes. Root external independent visibility/no-survivor check still necessary, especially hard kill. Clean runner cannot leave adopted zombies or forced signals.
3. Root lease additionally pins latest prospective gate file/SHA (distinct from active V2 gate), immutable GID sidecar SHA d74055f66a1461757ee8df1c080841fecc653aa82b65cca209be9ae7c292b771. Actual current quiet1401 prospective gate SHA 52666dd1023ddeb9dd44d3d20befa00ba713fc37475a0bdffd4a92e5df82a131, digest SHA52de653cd76d122f1e8e96df74e31637bb06f0b2d7d1d0ab62f5b86427bc3dcd. Actual metadata verification all28,132 source-path canonical digests present and all200 selected GIDs matched immutable V1 hold sidecar, 9,026 original GID rows, exact V1 and V2 removal SHA. Current gate may advance before start: root must supply latest gate filename/hash and verify same coverage, not assume current quiet1401 still latest. Retain byte-exact terminal status/controller log/last receipt and prospective gate/GID sidecar receipt under lock; independent verifier recomputes retained hashes and structural terminal/log/last receipt checks, source coverage and all GID holds. All root training lock and external pressure metrics unchanged. No training clearance.
 
## Command update (after actual root grant only)
Original WATCHDOG-PREREG.md command, substitute `watchdog_v2.py`. Actual lease JSON additionally needs:
```json
{
 "prospective_gate_file":"ACTUAL-LATEST-PROSPECTIVE-GATE-FILENAME",
 "prospective_gate_sha":"ACTUAL-LATEST-GATE-SHA256",
 "gid_sidecar_sha":"d74055f66a1461757ee8df1c080841fecc653aa82b65cca209be9ae7c292b771"
}
```
All prior lease fields unchanged. Root checks actual V2 stop15:00Z + QA first181 target10000, latest gate, source hold, no other root/agent jobs, measured preflight pressure and exclusive lease. Wrapper and independent V3 audit source preserved exactly. After actual run, use **bound audit executor** (not raw V3 standalone) and independent verifier:
```sh
B=$PWD/blackthink-audit/ram72
P=$B/endgame/see-timed-frozen-20261230
export PYTHONPATH=$PWD/blackthink-audit/.deps
python -B "$P/watchdog_v2.py" --qa "$QA" --qa-sha "$QA_SHA" \
 --lease "$LEASE" --lease-sha "$LEASE_SHA" --lease-id "$LEASE_ID" \
 --run-out "$B/endgame/see-timed-actual-UNIQUE" --watch-out "$B/endgame/see-timed-watch-UNIQUE" \
 --cpus 0,1,2,3,4,5 --monitor-cpu 6 --seconds 3600 --lease-seconds 3630 --floor-bytes 3250000000
python -B "$P/execute_audit_bound.py" --run "$B/endgame/see-timed-actual-UNIQUE" \
 --out "$B/endgame/see-timed-actual-UNIQUE/audit" \
 --receipt "$B/endgame/see-timed-watch-UNIQUE/audit-execution.json"
python -B "$P/verify_watchdog_v2.py" --watch "$B/endgame/see-timed-watch-UNIQUE" \
 --run "$B/endgame/see-timed-actual-UNIQUE" --audit "$B/endgame/see-timed-actual-UNIQUE/audit" \
 --audit-execution "$B/endgame/see-timed-watch-UNIQUE/audit-execution.json" \
 --qa "$QA" --lease "$LEASE" --out "$B/endgame/see-timed-watch-UNIQUE/independent-gate.json"
```
Root reviewer holdout_checkpoint asked re-review exact hashes. No more heuristic changes, no actual timed launch, no main/Champion/no training.
