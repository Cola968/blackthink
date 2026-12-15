# Local 12ms follow-up (not official Windows gate)

Exact RC1 and one-factor TTRFPVeto, one Linux search thread, 128 MB hash, cleared per position, sequential run, 504 positions per arm. Verdicts are exact cached move lookups only. All moves legal.

| Net | Off known gross / unknown | On known gross / unknown | Off total nodes | On total nodes |
|---|---:|---:|---:|---:|
| H512 | 24 / 11 | 24 / 15 | 10489854 | 9987303 |
| H256 | 17 / 3 | 19 / 4 | 11395840 | 11144576 |

No demonstrated fixed-time gain. H256's known count worsens; H512 shows no known-count reduction and more unresolved moves. Timing varies on this Linux runtime, therefore not a substitute for paired official Windows test. Do not release based on 25k alone. The local case13 red-green proof remains valid, but the candidate is not an accepted practical fix.
