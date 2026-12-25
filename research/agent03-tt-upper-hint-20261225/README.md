# BT-AG03-TT-UPPER-HINT-20261225
**RESEARCH ONLY**. Default-OFF isolated own-search candidate, exact MAX-A2 source parent `39f631be163c849088ffe4aa9b77fdf59b7fd0fe`, own Gen13 reference identity `134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96` (no network loaded or new search in this phase).

## Mechanism: missing useful upper-bound ordering hint
In exact parent `Search::negamax`, `best_move` is assigned only inside `s > alpha`, whereas `best` is updated inside `s > best`. At a completed fail-low, `best_move == Move()` even when a legal full-depth searched move produced the highest returned score. `searched_best` is tracked only for CorrHist and is not passed to TT. `TranspositionTable::store` preserves old move if the slot matches and caller supplies none, else writes none. Thus a miss or old empty hint can leave a completed upper-bound entry without its actual best-so-far ordering hint. Real `TranspositionTable` witness: score -100, bound UPPER, depth4, move0 even though fixture supplied a searched-move identity (5900). This is a storage-level witness, not a natural search trace or a correctness claim about the existing score. An upper-bound score is a bound, not an exact PV.

The next search probes `tt_move`, prevents IIR only when nonempty, and scores a legal `tt_move` first (`1<<30`). Losing an otherwise available move can therefore change search order and, with IIR enabled, subsequent nominal search depth. The hypothesis is that a consistently qualified useful hint helps repeated fail-low nodes; it may equally make search slower/less selective. No measured activation or gain yet.

`TTUpperHint=1` stores a hint only under all of these conditions:
- nonroot null-window node; no excluded move, no singular-exclusion ancestry; no preexisting hash move at entry;
- current highest returned score came from first move or a non-LMR-reduced move (normal current-node depth, after existing IIR/hindsight and extension logic; not a claim of exhaustive tactical truth); an initially reduced later move that becomes best clears the hint even if it was later re-searched;
- final bound UPPER, non-mate score, and original store move empty. Keep all existing score/depth/bound, halfmove buckets and replacement rules. Do not change PV or learning, only pass a legal generated move to the existing store function. No QSearch change, no TT layout/counter/allocation, no search option defaults changed. Enabling/disabling through UCI uses existing per-tunable history/hash clear. Multi-thread entry can race with a concurrent replacement: new hint does not strengthen/validate a bound; start with one thread only.

## Prior work screened
Exact base search/TT/UCI SHA-256 verified against AG03 SEARCH-INVENTORY. Prior feature inventory and 339 branch-name inventory inspected; no matching fail-low missing-hint arm located (not exhaustive across all branch contents). Different from QTTKeepDeep (overwrite protection at qsearch store), TTQuietHist (learning), TT slot alias/prefetch (speed), Rule50 clock-bucket/mate constraints, TTEval (numeric pruning), and QAC (contextual quiet-history). Does not retune NodeTM or LmrCutoffCnt, LMR fraction, continuation, pawn history, RFP or NMP. Claude's two ongoing matches unchanged. Existing archived/negative work not repeated.

## Actual small tests (one CPU; no full engine build)
- Actual baseline TT store/probe missing-hint witness exits 1 intentionally (fixture's expected behavior mismatch). `BASELINE-WITNESS.log` records exact score/move.
- RED compile before minimal helper/policy implementation fails for absent helper and default-off option; no unrelated error.
- GREEN: 5,788 cases PASS (5,760 eligibility/bound/mate/original/new-hint combinations, 24 selection/LMR checks, 4 real TT score/depth/bound/key/clock/generation parity cases). Actual candidate TT uses same exact baseline tt.cpp. No actual natural node activation tested.
- `g++ -std=c++20 -fsyntax-only` on changed search.cpp and uci.cpp PASS. No regression suite or full rebuild/Gen13 search run (exclusive heavy lease E098 in progress). Source-level OFF equivalence expected, not measured.

Reproduce from exact parent source with patch applied: compile `tests/test_upper_hint.cpp` plus `src/tt.cpp` with C++20 and the patched `src` include path; run executable. Baseline witness must instead compile/link against untouched parent sources. No profile/benchmark/NNUE loading required for these fixture tests.

## Next separate exclusive gate; do not activate today without lease
1. Fresh exact baseline and candidate full build, ordinary regression suite + UCI switch/actual network check; require 24 fixed positions ×50k nodes exact OFF parity on best/score/depth/nodes/PV. No games until all pass.
2. Diagnostic-only counter: eligible visits, successful nonempty hints passed to store, actual subsequent legal hint probes, actual IIR bypass due specifically to new hint (shadow/provenance instrumentation, no use in timed builds). Same 24 independent technical FENs at 200k nodes each, real Gen13/MAX options and Threads=1; do not count seeded data as real activation. Require >=100 naturally added hints and at least 6/24 actual output/tree differences; otherwise archive, no matches. Since IIR changes may increase searched depth/cost, report actual IIR/hint use separately. Guards stay fixed.
3. If justified, compare fresh paired fixed-node matches + independent time control under identical engine/NNUE/resources, openings frozen before outcomes; no early positive stopping or extrapolation from technical tests. Track legality and paired intervals; any cost must be measured in uninstrumented exclusive crossed runs. No Elo or adoption claim from this report.

0 €, PC OFF, no main merge/promotion or new transfer.
