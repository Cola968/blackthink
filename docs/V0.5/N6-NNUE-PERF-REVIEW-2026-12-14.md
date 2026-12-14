# N6 NNUE inference performance – static review and measurement plan (Claude, 2026-12-14)

**Status: nothing has been compiled-for-benchmark, run or measured yet (Codex holds the CPU slot). No speed-up is claimed.** Branch
`claude/n6-nnue-perf` (worktree `bt-nnue-perf`), based on `claude/n51-night`; only a `-fsyntax-only` check was done. Reference binary and nets are untouched; every change is output-neutral by construction and gated by the identity tests below.

Problem statement (owner): H512 searches at ~2.50–2.55 M NPS vs N5.1 ~2.88–2.99 M NPS (−12 to −15 %).

## 1. What the code does per node (src/nnue.cpp, src/evaluator.cpp)
- `Evaluator::push` (before every `Position::make`) computes the feature deltas and **eagerly** updates both perspective accumulators: per perspective read parent accumulator (1 KB at H512), 2–3 weight rows (1 KB each) and write the child accumulator → ≈ 10 KB moved per push at H512 (≈ 5 KB at H256). `l0w` is 8 king buckets × 768 × H int16 = **6.3 MB** (H512) vs 3.1 MB (H256): larger than L2 (512 KB/core on the 5700X), so rows come from L3 – the cost grows more than linearly with H.
- `Evaluator::evaluate` (stand-pat in qsearch, static eval in negamax) runs the SCReLU dense kernel once over 2×H lanes (AVX2, ~64 iterations at H512).
- King-bucket changes use Finny tables (16 slots/perspective).
- Production binary: Clang 23, `-O3 -march=znver3 -mavx2 -flto -static`, **PGO trained with `bench 9 <wdl-15 H256 net>`** (`tools/n5_build_w39.py`), not with an H512 net.

## 2. Findings (hypotheses with the code evidence; sizes of effects unmeasured)
| # | finding | evidence | output-neutral fix prepared |
|---|---|---|---|
| F1 | Accumulators are updated for **every** pushed move although many nodes return before evaluating: qsearch/negamax TT cutoffs, repetition/insufficient material, mate/stalemate, in-check nodes (no static eval at all) – `search.cpp` 215–245, 362–402 | code order: probe/draw checks precede `ev_.evaluate` | **Lazy accumulators** (`Evaluator::set_lazy`, UCI `NNUELazy`, bench arg `lazy`): push stores the deltas, `materialize()` applies the chain on first `evaluate`; counters `pushes()/evals()/applied()` measure the saved fraction. Wrapping int16 add/sub is order independent ⇒ bit-identical. |
| F2 | For king-bucket nets `push` assembled 12 bitboards (24 loads + XORs) for **every** push although only king-bucket changes need them | `evaluator.cpp` (old `push`) | `build_pending` builds the bitboards only for a bucket-changing king move |
| F3 | Dense kernel has one dependent int32 accumulator chain over 32 iterations/half | `dense_half_avx2` | two independent accumulators, 64-bit final reduction (same integers) |
| F4 | The existing microbenchmarks (`bench_nnue`, `bench_nnue_a2`) use **hot** rows (same indices every call) and a whole-search NPS; they cannot separate inference from search, and they hide the L2-miss cost of the 6.3 MB table | `tests/bench_nnue.cpp` | `tests/bench_nnue_split.cpp`: (A) update kernel hot vs cold random rows, (B) perft walk in three modes (make/unmake only, +push/pop, +evaluate) ⇒ ns/node of updates and of evaluate, (C) optional search with the lazy counters |
| F5 | PGO profile mismatch (H256 profile for an H512 net) | `n5_build_w39.py` line 17 | `tools/n6_pgo_build.py` builds the same flags with a chosen training net (build only) |
| F6 | Alignment is already fine: stack/finny/weights are 64-byte aligned, row stride 1024 B; `loadu` on aligned data has no penalty | `aligned_array`, `acc_ptr` | none needed |
| F7 | `update_avx2` covers (1,1), (2,1), (2,2) deltas = all real moves (quiet, capture, ep, promotion, castling); the scalar fallback is never used by the search | `update_avx2` | none |
| F8 | Software prefetch of the weight rows at `push` (rows known before the update) could hide L3 latency | design only | **not implemented** – measure F4(A) cold-vs-hot gap first; lazy materialisation already gives the prefetch a time window if needed later |
| F9 | AVX-512/VNNI not available on Zen 3 | CPU | no |

Upper bound reasoning (not a measurement): NNUE share of node time at H256 ≈ 25–30 % would explain a 12–15 % NPS loss when the H512 share doubles. Even eliminating all NNUE cost would not restore equality with a cheaper net; realistic gains come from F1 (fewer updates) and cache behaviour, expected single-digit percent.

## 3. Regression gates (all must pass before any build is used)
1. `tests/test_nnue_opt_identity.cpp` (CTest `nnue_opt_identity`): `evaluate_avx2 == evaluate_scalar` on random/extreme accumulators for H = 16…512 (incl. H not a multiple of 32); `Evaluator` lazy == eager == independent scalar refresh bit for bit over 120 random make/unmake/null playouts per net with random evaluate skipping (deferred chains), king-bucket changes, castling/ep/promotion; arch 1 and 2, Finny on/off, extreme weights.
2. Existing `test_nnue`, `test_nnue_kb`, `test_search`, `test_uci`, `test_perft` unchanged and green.
3. `tools/n6_nnue_opt_parity.py`: reference exe vs optimised exe with the **same frozen H512 net**: UCI `eval` integer and a single-thread fixed-node search (bestmove, depth, node count, score, PV) must be identical on the dev suite 504 + fixed tactical/endgame FENs (the 515 holdout is not used).
4. `tools/n6_nnue_speed_ab.py`: `bench 9 <net>`, 9 repetitions, arms alternating, identical node counts required.

## 4. CPU window needed (not started)
Estimated 25–30 min exclusive: build ref + optimised (no PGO) → identity test + CTest → parity script → `bench_nnue_split` (H512/H256) → speed A/B (`base` vs `lazy`) → optional PGO builds (`n6_pgo_build.py`, LTO+PGO ≈ several min per build) and A/B. Codex has the slot now; request is posted in the coordination note.

## 5. Independent quality assurance (task 5) – prepared, not run
`tools/n6_indep_suite_build.py` builds a development set and a separate frozen confirmation set (300 + 300 per category: middlegame, quiet_defence, convert, endgame, endgame_draw) from raw chunks not in the 25M pack, filtered against all pack keys, exclusion keys and (by board+side) the 504/515 suites; categories from mechanical rules on the stored teacher label and board only (never from engine mistakes). `tools/n6_indep_score.py` scores them like the 504 gate (Stockfish judge as assessment only, Move Overhead 0, budgets 25k/100k/12 ms, paired exact sign test). The dev set may be used for development; the confirmation set is opened once. The 504/515 suites are not touched.

## 6. Scaling plan (task 6) – see `N6-SCALING-AUTOMATION-PLAN-2026-12-14.md`; nothing started.
