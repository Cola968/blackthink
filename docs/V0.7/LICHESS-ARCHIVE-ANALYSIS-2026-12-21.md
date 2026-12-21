# Lichess archive analysis (357 games, 2026-12-07 .. 2026-12-21) - descriptive, not an Elo claim
Source: `gen2-run/lichess/games.jsonl` (built from the bot PGNs by `tools/n7_lichess_report.py`), PGNs archived in `gen2-run/lichess/archive/`.
Own score = wins+0.5 draws; 10 games have no result (Abandoned/Unterminated), they are excluded from W/D/L.

| Slice | W/D/L | Score |
|---|---|---|
| rated blitz | 34/12/63 | 36.7 % |
| rated bullet | 34/3/43 | 44.4 % |
| rated rapid | 54/8/41 | 56.3 % |
| rated classical | 7/0/3 | 70 % |
| casual (all) | 33/0/11 | - (weak/odd opponents; not comparable) |
| opponent <1800 | 47/0/0 | 100 % |
| opponent 1800-2200 | 88/8/11 | 86.0 % |
| opponent 2200-2600 | 22/14/48 | 34.5 % |
| opponent 2600+ | 5/1/102 | 5.1 % |
| white / black | 81/13/75 / 81/10/86 | 51.8 % / 48.6 % |

Mixed opponent strength dominates every slice (the matchmaking preferred high ratings), so time-control and version differences below are confounded.

## Versions (header values = environment of the launcher at bot start)
| Header version | binary sha | net sha | games | period | W/D/L | file with this hash found locally? |
|---|---|---|---|---|---|---|
| 0.2 | 30bccc09 | none | 48 | 12-08 .. 12-09 | 20/0/27 | no |
| V11 + N3 / 0.4 | b6358abb | ae2d213b | 6 + 92 | 12-09 .. 12-10 | 5/1/0 + 44/8/38 | no (same hashes, two different labels) |
| 0.4 | 2916de56 | 0f7ad3ea | 45 | 12-11 | 19/3/21 | yes: engines/n4b-v5 + n4b-v5a/N4b-B1.bnn |
| 0.4 | 3140311f | 0f7ad3ea | 128 | 12-11 .. 12-12 | 46/9/71 | yes: engines/n4b-v5a |
| 0.6.0 | 197abac0 | 134fc41c | 19 | 12-20 .. 12-21 | 13/2/4 | yes: engines/gen13-c0 (net = release net) |
| no header | - | - | 19 | 12-07 .. 12-16 | - | not assigned (no proof) |
Headers exist only from 2026-12-09 (bot library change). Hash/version/period are consistent for all rows with a header; for 0.2 and b6358abb no binary is left to re-hash, so those rest on the launcher stamp only. Nothing was assigned retroactively to the installed net. Version shares are confounded with opponent mix; no version ranking is drawn.

## Losses
161 lost games: all classified `chess` (Termination Normal: mate/resignation). **0 lost on time, 0 technical losses** in the PGN terminations; 21 games were won by the opponent flagging. 10 games Abandoned/Unterminated (result missing, cause not in the PGN).
Clock check (PGN %clk, 1 s resolution, 342 games): own minimum clock never below 3 s in any game; median own final clock bullet 37 s (of 60 s), blitz 72 s, rapid+ 165 s. No loss ended with <2 s. So the 350 ms client + 100 ms engine overhead did not cause time losses; the engine rather leaves a lot of time unused (strength cost possible, not measured). Squandered winning positions: not yet analysed (needs engine analysis; planned as a small sample, outside the prioritised tests).

## Next
1. Time management: measure move-time use vs. allowance with Move Overhead 100 -> 50 ms and client move_overhead 350 -> 150 ms in a controlled A/B only after the bot has played a few games with the current values (no uncontrolled change).
2. Sample analysis of lost games (e.g. 40 games, 1 thread, fixed depth) in a free window.
