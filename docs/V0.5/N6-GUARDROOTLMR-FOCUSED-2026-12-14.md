# GuardRootLMR focused check — 2026-12-14

## Scope and pinned inputs

This was one isolated toggle test of the existing `GuardRootLMR` UCI option (default off; when enabled it caps quiet root-move LMR at one ply). No source or production binary was modified. CPU slot was explicitly released by Claude in `claude/n51-night` at 18:11 Europe/Berlin; the tested binary is the already-built diagnostic snapshot.

- Engine: `_n6-acceptance/diag-src/build/blackthink-diag.exe`
- Engine SHA-256: `39a118895d4806fd7c27ee4eb1480ae53bec72e34105d28b012ba4fcf3e27a96`
- Network: H512-25M, SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`; engine confirmed `EvalFile loaded: hidden 512`
- Threads=1, Hash=128 MB; each search used `ucinewgame`; same engine and network for both arms.
- Control: GuardRootLMR=0. Treatment: GuardRootLMR=1. Only this option changed.
- Position indices 138, 149, 251; one `go nodes 25000` and one `go movetime 12` run per arm.

## Results

| Index | Reference / prior miss | 25k control | 25k GuardRootLMR | 12ms control | 12ms GuardRootLMR |
|---:|---|---|---|---|---|
| 138 | b5d3 / f7f5 | f7f5, +398 cp, d5, 20,320 nodes | f7f5, +398 cp, d5, 19,828 nodes | f8c8, +560 cp, d1, 49 nodes | a7d7, +517 cp, d2, 465 nodes |
| 149 | e6h3 / e6f7 | e6f7, +239 cp, d7, 24,144 nodes | e6c4, +230 cp, d7, 18,692 nodes | a1a3, +375 cp, d2, 263 nodes | a1a3, no completed info line | 
| 251 | d8c8 / e6b3 | e6b3, −119 cp, d7, 19,107 nodes | e6b3, −120 cp, d8, 18,922 nodes | d8c8, −40 cp, d2, 296 nodes | d8c8, −40 cp, d2, 296 nodes |

## Decision

**Negative for the targeted quality hypothesis; do not promote GuardRootLMR.** At 25k it rescues none of the three known misses: 138 and 251 keep the same wrong choice; 149 changes to a third move that still misses the recorded reference. At 12 ms the completed depths were only 1–2 and one treatment produced no completed `info depth` line, so those samples are too shallow/noisy for a quality conclusion.

Because the focused result was not positive, the planned 504 suite, untouched holdout and SPRT were not run. No N6 gate changed: H512 remains 25/504 at 25k and 24/504 at 12 ms, above the ≤8 target. Its separate +52.6 Elo H1 result against N5.1 remains preserved and unmodified.

No code patch was justified by this result. The traced differences remain search-tree sensitivity hypotheses; this experiment does not establish a general implementation bug. CPU was returned to Claude after the final process exited. The detailed raw run is local at `_n6-acceptance/diag-src/build/guard-root-lmr-focused.json`.
