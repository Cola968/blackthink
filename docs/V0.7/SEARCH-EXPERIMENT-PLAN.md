# N7 Search Experiment Plan

Frozen baseline: 0ff228fb1284ce10d11d61c4fe72427ad1642db6  
Research head at first candidate: d24210bcf6cc74af784cc4c150f4d3ea0207b52d  
No network changed or bundled. No current N7 lease; runtime rows are NOT RUN.

| ID | Hypothesis | Status/default | Memory | Regression | Build | Fixed-node | Time/SPRT | Risks / decision |
|---|---|---|---:|---|---|---|---|---|
| S04 PawnHist | Quiet move evidence grouped by pawn bucket + stm + piece + destination may generalize beyond butterfly from/to history. | IMPLEMENTED; off; weight 1/4 | 384 KiB/Search when enabled | default-off score, weight, clear, cutoff-learning tests added | NOT RUN | NOT RUN | NOT RUN | collisions/correlated signals; retain only if free-search quality and games support it |
| S06-A | Improve LMR context only where trace shows current reduction misses a relevant signal. | PLANNED | none | NOT RUN | NOT RUN | NOT RUN | NOT RUN | no code candidate until trace identifies a signal |
| S06-B | Alternative re-search-depth adjustment for unexpectedly strong reduced quiet moves. | PLANNED | none | NOT RUN | NOT RUN | NOT RUN | NOT RUN | must not duplicate existing post-LMR path |
| S06-C | Modify LMR using separately measured continuation evidence. | PLANNED | none | NOT RUN | NOT RUN | NOT RUN | NOT RUN | validate ContHist in isolation first |
| S07-1 | Validate current 1-ply continuation table and update policy. | AUDIT/PREP | existing table | test gaps listed below | NOT RUN | NOT RUN | NOT RUN | historical ~−2.6 Elo is INCONCLUSIVE; exact manifest required for reuse |
| S07-2 | 2-ply context contribution independently. | Existing option-backed | existing table | component tests needed | NOT RUN | NOT RUN | NOT RUN | may correlate with butterfly and PawnHist |
| S07-4 | 4-ply context. | compile-time disabled (cont4=0) | if enabled, additional table | NOT RUN | NOT RUN | NOT RUN | NOT RUN | defer until 1/2-ply are measured |

## Required sequence

1. Lease readback and exact source/network/binary identities.
2. Build/test default first; save compiler, flags, hashes, full output.
3. Verify UCI options and reset semantics.
4. Fixed-node screen each isolated option with paired FEN/start seeds; compare best move, score, nodes, effective depth, ordering and per-position changes. Screens reject only.
5. Strongest option gets fresh-opening/time-control confirmation; no overlapping matches.
6. Confirm combinations only after individual success; do not sum gains.
7. For every stage report W/D/L, pentanomial, Elo + interval, LLR, NPS, forfeits, network and binary hashes.

## PawnHist technical contract

- Hash index is an 8-bit reduction of existing pawn index. It is not a unique position id.
- Entry key is ((stm*256 + pawn_bucket)*6 + piece_type)*64 + to.
- Quiet moves only. History is ordering only, not evaluation/pruning.
- Updates are a gravity-bounded cutoff reward and previous-quiet malus; score contribution uses integer weight/4.
- Option changes and new-game clear behavior should be verified. No strength result is claimed.


## S00 SMP evaluator-transition reset regression

| ID | Hypothesis | Status/default | Regression | Build/runtime | Decision |
|---|---|---|---|---|---|
| S00 | Helper Search objects outlive individual searches; evaluator changes must clear their private histories to prevent old-network ordering state carrying into the next network. | IMPLEMENTED on N7 branch; affects only evaluator changes | test_uci seeds helper history and asserts clear after EvalFile and EvalMode; tests restore evaluator mode after check. | NOT RUN | Functional fix is statically justified; hold pending focused CTest. No Elo claim. |
