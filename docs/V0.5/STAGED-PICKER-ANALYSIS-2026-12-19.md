# Staged move picker: analysis (2026-12-19)

## Existing ordering (src/search.cpp)
- `generate_legal` is eager and fully legal; there is no pseudo-legal stage, so "lazy legality" does not exist to be saved (PR #52 also keeps `lazy=false`).
- `score_moves` scores EVERY move up front: TT/root move 2^30; captures 2^24 + MVV*16 - LVA/16 (+ capt_hist/8); with BadCaptOrder a `see_ge` call per non-promo capture (eager); promos 2^23; killers 2^22; quiets history + cont_hist; threat bonus +4096. Then `pick` = selection sort per move (O(n^2) worst case).
- After a beta cutoff on the first move(s), the scoring (history lookups, SEE) of all remaining moves was wasted.
- Qsearch pre-filters by SEE and then scores; unchanged.

## StagedPicker (src/staged_picker.hpp, option `StagedPicker` 0..1, default 0)
Works in place on the legal list, reusing the caller's score array (no extra stack; a first version with its own 1 KB array overflowed the 2 MB main stack in bench).
Stages: TT/root move -> partition captures+promos to the front, score by MVV-LVA/capt-hist only -> pick best; SEE is evaluated only for the capture about to be returned, losers are parked in [ce,te) -> killers (looked up in the quiet region) -> quiets scored only on reaching the stage (history, cont-hist, threat bonus) -> parked bad captures by MVV-LVA.
Invariant: each move is returned exactly once (swaps inside one array); TT move not repeated (moved to slot 0, stage regions start after it); a TT move not in the list is ignored.
Differences vs old order (so bestmove may differ; this is intended): bad captures always last (like BadCaptOrder=2), threat bonus only on quiets, killers precede history even if killers are captures-free only.
Option off: bench 5 = 34256 nodes, identical to HEAD build.

## PR #52 review (fetched refs/remotes/pr/52)
Adds `lazy_order.hpp` (`pick_deferred`: optimistic score + fallback, resolve SEE only for the current max) and wiring in score_moves. It is a lazy-SEE trick inside the old global-sorted scheme and only matters for BadCaptOrder>0. It leaves history/quiet scoring eager. Overlap: the lazy SEE idea is subsumed by stage 2 here; the two changes touch the same lines of score_moves/loop and would conflict textually. Recommendation: do not stack both; if PR #52 is merged first, keep StagedPicker as a separate path (it does not use score_moves), no code reuse needed. Tie order of pick_deferred reproduces the eager order exactly, so PR #52 itself looks behaviour-preserving (not exhaustively verified).

## Tests
tests/test_staged_picker.cpp: set-equality of picker vs legal list (3 trials per position: no TT, TT, junk TT; random killers) over random walks from 22 FENs (check evasions, promotions, en passant, castling, mates); depth-9 search legality and nodes-to-depth on/off (speed/ordering metric only, no strength claim).
