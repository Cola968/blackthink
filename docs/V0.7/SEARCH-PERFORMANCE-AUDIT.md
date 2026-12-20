# Search Performance Audit (static)

Target: Ryzen 7 5700X, 32 GB RAM, Windows, AVX2. Base source is 0ff228fb1284ce10d11d61c4fe72427ad1642db6 plus isolated S04 PawnHist. Benchmarks: NOT RUN (no lease).

| Component | Source observation | Candidate measurement |
|---|---|---|
| Move sorting | score_moves scores the generated list; pick selection-sorts one best remaining move each time. | Count generated/scored moves and comparisons; staged picker only if it avoids enough work to repay stage transitions. |
| Quiet history | Butterfly plus optional 1/2-ply continuation and optional low-ply; S04 adds one vector lookup only when enabled. | Default-off parity; warm/cold cache NPS and nodes-to-depth. |
| Captures | MVV-LVA plus optional capture history; negative SEE stage has helper logic. | Measure duplicate SEE calls in ordering/pruning. |
| LMR tables | Integer and 1/16-ply tables precomputed in apply_params; context modifies table result. | No logarithm in per-move path. Inspect signal lookup branches. |
| NNUE / accumulator | Evaluator push/pop and eval are called through search; refresh/incremental rates are not profiled here. | Count refresh, incremental updates, evaluate calls, TT score reuse. |
| TT | Shared by Lazy SMP, packed atomic operations; optional TTEval reuses a TT score, not raw static eval. | Measure hit/cutoff/bound utility and cache behavior before changing entry size. |
| Allocations | Search owns vectors for optional tables; S04 allocates once on activation, not per node. | Count allocations over representative search after lease. |
| Root effort | from*64+to conflated promotion types. | Implemented separate 192-slot promotion extension; source-level regression added. NodeTM strength test NOT RUN. |

## Priority order

1. Default parity and option correctness.
2. NNUE eval-call and accumulator-refresh counts.
3. Repeated SEE/legal generation work.
4. TT probe/cutoff and cache locality.
5. MovePicker comparisons and allocation count.
6. AVX2 dispatch parity/performance under exact Release flags.
7. Multi-thread scaling only in assigned window.

No NPS gain is estimated. Isolated variants need identical flags, net, positions, hash, threads and repeated measurement. Playing strength is a separate time-control question.


## S04 scoring-path refinement

Static inspection found that the first PawnHist implementation recomputed the pawn hash for each quiet move during score_moves. The pawn structure does not change while one move list is scored. Refactored to compute the side/pawn-bucket base once per node and reuse it for all quiet moves; the cutoff update computes the same base once for its winner and prior quiets.

The table lookup and entry formula remain equivalent. Existing PawnHist score tests seed through the full-index helper and read through score_moves, so they check base/index agreement. Functional tests and any speed effect remain NOT RUN. This is a plausible avoided hash computation, not a measured NPS gain.


## S07 continuation-history allocation refinement

Static code showed ContHist allocates three full tables even though compile-time cont4=0 and the scorer/updater visit only the 1-ply and 2-ply contexts. Changed lazy allocation to use three tables only if cont4 is compiled on; otherwise two. One table is 1,179,648 bytes (1.125 MiB), so this reduces enabled ContHist storage by that amount per Search object; at 16 objects the saved allocation is 18 MiB. This is storage reduction only; no speed or Elo result is asserted.

A test now checks no allocation with ContHist off and exact table count when on. Test/build NOT RUN. If cont4 is later enabled, the allocation expands to three tables and the test follows the compile-time value.


## Correction History optional-storage review

CorrCont2 was constructed eagerly in every Search instance (12×64×12×64 int16 = 1,179,648 bytes each), though the option defaults off. It is now allocated only when CorrHist=1, CorrHistMode=0 and CorrCont2=1; disabled/inapplicable modes release the optional vector. Guards prevent a read/write through an empty vector if optional allocation fails. At 16 Search objects, default state avoids 18 MiB of this table. One test checks inactive modes, active allocation and release; NOT RUN. This is a memory footprint reduction only, not a measured search-speed result.


## Optional history storage lifecycle

ContHist, LowPlyHist and PawnHist vectors now release storage when their UCI option is disabled, then allocate a zero-initialized table on re-enable. The allocation/release/reinitialization regression is added but NOT RUN. Approximate storage per active Search: ContHist 2.25 MiB with cont4=0; LowPlyHist 32 KiB; PawnHist 384 KiB. This only reduces memory for inactive optional features; no speed or strength claim is made.

## PawnHist lazy bucket computation

PawnHist now computes its pawn bucket on first quiet move in score_moves, rather than at node entry. Tactical-only lists (common in QSearch) do not need a pawn-hash computation at all. The quiet scoring lookup remains the same. This is a source-level optimization hypothesis only; default-off behavior and active-mode speed are NOT RUN / NOT MEASURED.


## ContHist4 optional memory

The new default-off `ContHist4` mode increases the existing two-table continuation-history storage by one table of 12×64×12×64 int16 entries: +1,179,648 bytes (1.125 MiB) for each Search object where `ContHist=1`. No table is allocated when ContHist is off. This is a static byte count; RSS/cache effects and NPS are NOT MEASURED.


## External Claude update reviewed — 2026-12-20

Claude's `docs/V0.7/FASTCHECK-VALIDATION.md` (blob `cd7b07cb2d3325773931654ca701be8ea98a9aa1`) reports, as of 19:45, Windows builds for baseline/FastCheck/PGO/FastCheck+PGO (A–D) from the 0.6.0 source and matching fixed-node outputs on 20 positions at 1M nodes. Mirror-source variants MA/MB are built; PGO MC/MD were still in progress. No NPS or timed-strength result is reported. An exclusive `cpu_tc` window is planned for 2026-12-21 09:20. Codex will not duplicate FastCheck or PGO correctness/parity work; its remaining performance audit stays focused on independent search/TT/NNUE hot paths pending a separate lease.


## SEE hot-path review — 2026-12-20 (static, not measured)

Current `src/search.cpp` has distinct SEE consumers:
- `score_moves()` classifies captures at threshold 0 only when `BadCaptOrder` is enabled (around current line 214).
- Main-search late-move SEE pruning tests captures at a depth-dependent negative threshold and quiet moves at a separate negative threshold (around line 689).
- ProbCut tests captures at `pcbeta - static_eval` (around line 628); null-move threat recognition uses threshold +1 (around line 601).
- QSearch first keeps captures with `SEE>=0` or a mate exception before sorting (around line 348); optional bad-capture ordering can then evaluate surviving captures again.
- Root trace computes an additional SEE class only under diagnostic tracing (around line 788), so this is not default overhead.

A bounded reuse candidate exists only for option combinations that already perform the zero-threshold classification: carry a per-move `SEE>=0` fact into the later move loop and skip a redundant second SEE call when its threshold is <=0. A nonnegative exchange score necessarily passes any nonpositive threshold; negative-SEE captures still require the original threshold test. The cache must follow moves through selection swaps and must not affect quiet moves, promotions, ProbCut's positive thresholds, or the +1 threat check. QSearch's mate-exempt negative-SEE captures require preserving their original classification. This is a hypothesis for a small opt-in microbenchmark, not an implemented change or an NPS claim. The first screen should compare BadCaptOrder/SEE-prune combinations and verify identical move scores and node results before any speed test.

Full staged move ordering remains a larger candidate: today all generated moves receive scores before iterative selection; a staged picker might defer some quiet scoring but adds state/control complexity. No evidence yet shows scoring rather than SEE/evaluation/search work is a material bottleneck. Do not start that rewrite without profiler evidence.
