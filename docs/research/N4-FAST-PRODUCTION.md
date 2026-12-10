# N4-Fast deployment gates (no deployment)
The target YAML is a non-secret overlay, not replacing the ignored live config.
First use the established switch_verified_release.py workflow. Exact N4 accepted
network tests do NOT validate a new binary/dirty search snapshot. Require a
reproducible source commit, own network hash, internal fixed-node and time-control
acceptance, 50-move/mate/illegal-move tests, preflight from both colors, actual
event-stream plus single casual game, and safe rollback. Never restart in a game.
Preserve existing client, token, human slot, challenge settings and rate-limit state.

The current N4 safety binary lacks Threads and SyzygyPath, so the target overlay
is intentionally blocked by check_n4_fast_target.py. Port and test tablebase
support against N4 first; verify the complete 3–5 WDL/DTZ set and rule-50 root
moves. 4 threads + ponder per game is not feasible for four concurrent games on
8 physical cores. Begin with one active game at 4 threads, or 4 games at single
thread and ponder off, then measure combined latency and time forfeits. 200 ms
overhead is a target, not a proven optimal bullet setting. Do not start a
heavy benchmark, selfplay or labeling job on the bot host while it is active.
Use existing run_exclusive.py lease and supervisor controls. No score book labels
from outside Blackthink; use verified neutral book and installed client schema.
