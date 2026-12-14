# Move Overhead check of the GuardRootLMR 12 ms samples (Claude, 2026-12-14)

**Finding: Codex' 12 ms GuardRootLMR samples were invalid (configuration error).** `search.cpp:725`: with `go movetime T` the budget is `max(1, T − Move Overhead)`; the UCI default is 30 ms. Codex' report lists only Threads=1 / Hash=128, and its runner (`diag-src/compare_root_lmr.py`) sets no `Move Overhead` → a 12 ms request became **1 ms** (depth 1–3, 49–683 nodes, some runs without a completed `info depth` line). The 25k-node samples are unaffected (node-based).

Reproduction (`tools/n6_guard12ms_check.py`, Codex' diagnostic build 39a11889…, H512-25M 38f96fad…, Threads 1, Hash 128, 5 samples per cell, raw `n6-diagnosis/GuardRootLMR-12ms-overhead-check.json`):
- Overhead 30: depth 1–3, 49–683 nodes, 4 of 30 samples without any completed line → reproduces Codex' shallow results.
- **Overhead 0:** 12 ms ≈ 8k–20k nodes, depth 4–8; 14 of 15 cells identical across the 5 samples (one 138 sample stopped earlier at depth 4).

| idx (ref) | GuardRootLMR=0, 12 ms, overhead 0 | GuardRootLMR=1, 12 ms, overhead 0 |
|---|---|---|
| 138 (b5d3) | f7f5 (d5, 20,320 n; one sample f8e8 d4) | f7f5 (d5, 19,828 n) |
| 149 (e6h3) | h2h4 (d6, 11,035 n) | e6c4 (d7, 18,692 n) |
| 251 (d8c8) | e6b3 (d7, 19,107 n) | e6b3 (d8, 18,922 n) |

**The negative conclusion stands**: with a valid time budget GuardRootLMR=1 does not find the reference move in any of the three (and idx 149 changes between two non-reference moves). Only the 12 ms measurements were repeated; the 25k results were not.

Note for all 12 ms tests: set `Move Overhead=0` (my quality-gate/diagnosis runs and the fastchess SPRT logs do; only Codex' ad-hoc UCI runner did not).
