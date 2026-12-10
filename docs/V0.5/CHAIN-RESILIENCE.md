# N4 test chain: resilience against VM recycling

Measured in the cloud VM (2026-12-10): the machine is recycled whenever the session idles; all processes die, `/home/user` (ext4 on /dev/vda) persists.
No cron, no atd, no systemd (`systemctl is-system-running` = offline, PID 1 is the session's process API). The only external wake-up mechanism
is a scheduled task of the session (one-shot reminders worked; a recurring task was denied by the permission classifier on 2026-12-10, twice),
so **no automatic external restart is available**: the chain only restarts when a session turn runs `ensure_running.sh`.

What is in place (all restart-safe, none changes a game or a statistic):
- `tools/sprt.py --state`: one fsync'd JSON line per finished colour-swapped pair; truncated last line dropped, duplicate pair indices ignored,
  games of unfinished pairs are replayed from scratch (never counted twice); the PGN is regenerated from the state.
- Per-state `flock` (`<state>.lock`): a second runner on the same state refuses to start; the kernel releases the lock when the process dies.
- `<state>.cfg.json`: candidate/baseline binary SHA-256, options, time control, openings SHA-256, SPRT bounds. A resume with a different
  configuration is refused ("use a new --state file").
- `--checkpoint-every 5 --checkpoint-cmd tools/chain/state_sync.sh`: after every 5th finished pair an atomic compact `<state>.ckpt.json`
  (pairs, W/D/L, pentanomial, LLR, contiguous pairs, next opening index, config hashes) is written and the state is pushed (detached, one at a
  time, failures ignored) to the branch `claude/n4-state` (directory `n4/`), outside the VM.
- `ensure_running.sh`: restores missing/shorter state files from `claude/n4-state` (`tools/chain/state_restore.sh`), refuses to start when
  `pgrep` sees a chain and `chain.lock` is held, and starts the chain under `flock -n chain.lock`.
Tested on a scratch state: kill/resume 11/11 pairs, second runner refused, config mismatch refused.
