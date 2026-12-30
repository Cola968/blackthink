# External timed watchdog prereg — no actual execution
Source-only separate wrapper around exact reviewed timed_runner_v2 SHA 9af929a15b325fe96683dda8072fd6430ad7e2c45cad5a03a362a85c116454af, V3 audit SHA 6b001462da880246997b8dcec3ea545bd2381ee777cbd95422551cd4822070a5; pre-result manifest SHA e5699f170829d1e32923945f79019b50272542e7d0b96bcdc9c77cf172701cf4. No change to chess/time protocol or cohort. No actual V2 lock attempted, no real idle test, no engine/search/timed game. Actual synthetic metadata pass0.360s; temporary dummy flock, CPU-rate arithmetic, steady thresholds, PID identity/ancestry/orphan/reuse, early-boundary reject, fake lease pin and training-lock reject; no process launch. Four exact private readbacks.
 
- watchdog.py SHA 5373181d46d9f6f27eb4cc8892b5240aa3c60fd9e744d492dbe9f5e9f4ea5b20
- verify_watchdog.py SHA a2511cdf1b4aa012656b5055f7338debc71051b227e058f73a15c0e5ed362429
- test_watchdog_synthetic.py SHA 4816f609a740813d95c95d271ae49df8f5090c99691e27473a014c515ee49540
- watchdog-synthetic.log SHA 479ba010ebeb37de4850b30ebbb0d0fabf5bda6be10b43b949aecccb5231001c
 
## Root gate / pressure rules, frozen prelaunch
Actual UTC wall>=2026-12-30 15:00Z (not early terminal), exact switch SHA d6260633e2a7a8fd51348162940bd78b61401e0572f2547b095e14d1531dcb0f / first V2 wave181 / active gate SHA 3a4ab6cc89be97cccaf7ff8475f232738926d20b0e3f2dd7aade0533a3bcb90f. Existing production lock read-only open and nonblocking exclusive flock through preflight, entire actual runner and cleanup. No production file modification. Require clean V2 DEADLINE_COMPLETE updated >=14:58:30Z (controller reserves 90s), matching final WAVE_COMPLETE controller log stop_utc15Z, last receipt, next_wave and totals. Require root actual independently verified first10000 QA exact SHA; status COMPLETE_FIXED_COHORT_QUARANTINE_ONLY, no clearance, first181, 10000 complete natural eligible/held, unique GID/seed, cutoff and six workers per wave, exact receipt/ledger pins linked to same active gate. QA file/lease/terminal/log unchanged through run. Root authenticated no-other-jobs/external CPU exclusivity and training lock, not inferred from hashes. Root lease wall issued within5min, expiry covers monotonic total watchdog lease; runner budget20–60s shorter. No post-launch extension/restart.
 
Preflight 5s between exact selected-CPU /proc/stat samples, require each idle>=80%, steal<=10%, iowait<=5%; can fail/recheck only before any engine launch with a new fresh output and valid root lease. Preflight/match/final floors disk>=3.25GB, MemAvailable>=2GiB. Live durable sample every8s, fail gap>15s, immediate resource floor or extreme steal>50%, three consecutive intervals of any selected CPU steal>15% or mean>10%, any iowait>25% or mean>10%, or global runnable count>visible CPU count+2. No single runnable spike abort. These are conservative sampled external pressure criteria, not dedication or exact proof of no contention; global loadavg/runnable can include other host tasks outside namespace. No PSI/cgroup metric assumed available. Root must separately verify no other root/agent jobs on leased CPUs and actual free headroom; 4–6 workers plus separate monitor CPU. Raw byte journal growth may be significant, floor guard is mandatory.
 
Wrapper launched actual runner in own session (runner own workers setsid); tracks exact live parent/child ancestry and group identities from same namespace /proc, PID start ticks, affinity. Prior-known exact group membership preserves authorized orphan discovery; no arbitrary process scanning/kill, only authenticated descendants, pidfd exact signals (PID reuse protected), runner TERM handler first then exact owned remaining processes. Unknown unanchored group members retained/not signaled and block clearance. Unexpected cleanup signal after claimed clean exit invalidates primary; independent root no-survivor check still necessary, including external hard-kill scenario. Monitor journal fsync, process group discoveries, samples, final floors. Separate verifier independently recomputes counters and sustained streaks, checks pressure/lease/source/runner/audit hashes and clean worker groups, V3 200 complete pairs and 400 games plus whole source-key union. External pressure failure invalidates primary even if all chess games complete. No official Elo, no training clearance.
 
## Actual root command template (not executed)
Root creates **actual verified** lease JSON (below schema is a template, never authorization by itself), independently checks CPU exclusivity/pressure, provides actual QA SHA, exact root lease SHA, selected CPU list and fresh unique paths. Example 6 lanes 3600s runner budget, watchdog3630s total.
```sh
B=$PWD/blackthink-audit/ram72
P=$B/endgame/see-timed-frozen-20261230
export PYTHONPATH=$PWD/blackthink-audit/.deps
python -B "$P/watchdog.py" --qa "$QA" --qa-sha "$QA_SHA" \
 --lease "$LEASE" --lease-sha "$LEASE_SHA" --lease-id "$LEASE_ID" \
 --run-out "$B/endgame/see-timed-actual-UNIQUE" --watch-out "$B/endgame/see-timed-watch-UNIQUE" \
 --cpus 0,1,2,3,4,5 --monitor-cpu 6 --seconds 3600 --lease-seconds 3630 --floor-bytes 3250000000
# Always run salvage/V3 audit on partial or complete game journals where setup exists.
python -B "$P/timed_audit_v3.py" --manifest "$P/manifest.json" \
 --run "$B/endgame/see-timed-actual-UNIQUE" --out "$B/endgame/see-timed-actual-UNIQUE/audit" \
 --source-keys "$P/eval-only-source-paths.hex" --source-gids "$P/eval-only-source-game-ids.txt"
# Independent pressure + chess audit check; no primary if any gate invalid.
python -B "$P/verify_watchdog.py" --watch "$B/endgame/see-timed-watch-UNIQUE" \
 --run "$B/endgame/see-timed-actual-UNIQUE" --audit "$B/endgame/see-timed-actual-UNIQUE/audit" \
 --qa "$QA" --lease "$LEASE" --out "$B/endgame/see-timed-watch-UNIQUE/independent-gate.json"
```
Lease JSON fields (root must populate real values after validation; placeholders deliberately invalid):
```json
{
 "schema":"SEE_TIMED_ROOT_LEASE_V1",
 "lease_id":"ROOT-ACTUAL-UNIQUE",
 "cpus":[0,1,2,3,4,5],
 "monitor_cpu":6,
 "no_other_jobs_verified":true,
 "training_locked":true,
 "qa_sha":"ACTUAL-INDEPENDENT-QA-SHA",
 "gate_sha":"3a4ab6cc89be97cccaf7ff8475f232738926d20b0e3f2dd7aade0533a3bcb90f",
 "manifest_sha":"e5699f170829d1e32923945f79019b50272542e7d0b96bcdc9c77cf172701cf4",
 "source_key_sha":"0410ce3c698e68b4be43a037fcca0e4157926e11e1392ae728f3eb04c0a0170d",
 "source_gid_sha":"355b8f6c7770524956f6f6fbd341cbaae81ee3361d8526a68459c014f9f83844",
 "issued_utc":"ACTUAL-UTC-AFTER-15:00Z",
 "expires_utc":"ACTUAL-UTC-LEASE-EXPIRY"
}
```
No timed launch until root independent re-review, V2 boundary and QA, source hold, and actual lease. User's 400 games pending.
