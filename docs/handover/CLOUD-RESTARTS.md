# Cloud restarts during the V0.3 campaign — findings and measures

## Observation
Run `B_s4_vs_s3` (400 pairs) was restarted 7 times (`--- (re)start` lines in
`docs/test-logs/v0.3/matches/B_s4_vs_s3.txt`). Pairs finished at each restart (from the `resumed N finished pairs`
lines): 51, 102, 152, 202, 253, 303 — i.e. **50–51 pairs per restart interval**, restarts spaced 59–61 minutes apart
(00:42, 01:41, 02:40, 03:40, 04:41, 05:42 UTC), the last one at 06:20 UTC.

## Interpretation (supported by the data, not by provider documentation)
- Restart times coincide with the wake-ups of the hourly scheduled task, and `uptime` was ~0 min at every
  wake-up: the container is recycled while the session is idle, and processes do not survive.
- Fifty pairs is what an *undisturbed* run finishes in about 5 minutes (observed 10–20 pairs/min with three concurrent
  games when the session is active). The campaign therefore computed only while a session turn was active
  (about 5 minutes per hour) and made no progress while the session was idle.
- Disk contents (repository, scratch files, state files) persist across restarts; only processes are lost.

## Measures
1. **Restart-safe runs** (`tools/sprt.py --state`, hardened): one atomic, fsynced record per finished pair (result + both
   games as PGN); a truncated last line is dropped, duplicate pair indices are ignored, the PGN is regenerated from the state.
   Pairs in flight at a kill are replayed from scratch, so nothing is lost or counted twice.
   Found and fixed while auditing: the PGN stream was buffered and lost games at every kill. **`B_s4_vs_s3.pgn` is
   incomplete (762 of 800 games; 6 pairs have only one game stored)** because B4 ran with the old code. The result of B4 is
   not affected: it is computed from `B_s4_vs_s3.state.jsonl` (400 complete pairs, no duplicates, penta/WDL recomputed and
   equal to the log). `tools/sprt_replay.py` reports the PGN gap as a PROBLEM on purpose. Runs started with the hardened
   `sprt.py` (B5 onwards) store the games inside the state record, so state and PGN cannot diverge.
2. **Keep the session active** while runs are executing (continuous work / waiting inside a turn instead of idling
   between hourly wake-ups). This is the actual speed-up: it removes the ~12x idle penalty.
3. `tools/run_campaign.py` (cross-platform, same resume logic) and `CODEX-WINDOWS.md` are the fallback if the cloud
   cannot be kept active.
