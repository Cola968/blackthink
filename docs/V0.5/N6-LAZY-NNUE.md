# N6: deferred NNUE updates (experimental speed branch)

Parent: `chatgpt/n6-fast-pipeline` @ `8d8ad56c2ae8de46284de8e9286fe9c5c8723a0e`.
No teacher labels, weights, feature meaning, evaluation scale or search heuristics
are modified. Keep the parent executable as the reference. This branch is not
a confirmed speed or strength winner and is not a release.

## Changes

- Store move feature deltas per ply and perspective instead of immediately
  computing both accumulator vectors. Materialize the chain on demand; reuse
  the resulting vector if a node subsequently requests it again.
- Null moves alias their preceding real board; no vector copy. Cache integer
  raw NNUE output for each side-to-move on that real board. Invalidate both
  cache entries when a real move reuses a stack frame or at root reset.
  Classical hybrid evaluation remains separate.
- A king bucket change materializes just that perspective via the existing
  Finny refresh. Construct the post-move piece bitboards only for this case.
- Inline feature index and king bucket functions. Output bucket uses three
  union-popcounts instead of six counts of disjoint piece sets.
- All new state is local to the Evaluator instance. No shared history or TT
  change. Normal scalar and AVX2 kernels remain unchanged.

## Linux checks

AVX2 release build, deferred accumulator and exact scalar-score comparisons
over 1,019 diagnostic FENs (504 + 515, used for technical parity only).
For each of four synthetic BT-A2 networks H256/H512/H768/H1024 and one
archived trained BT-A1 H512 network:

- 39,575 full scalar reference checks (197,875 total), no mismatches.
- 9,119 deferred chain checks, 63,868 skipped immediate evaluations,
  14,445 null moves, 64 castles, 42 en passant moves and 306 promotions.
- Reuse of stack frames across branches and unwind checked.

40k fixed-node direct label ABBA comparisons, 100 FENs per network/policy,
all TSV fields identical (ID, score, depth, bestmove, actual node count).
Two networks (trained BT-A1 H512 and synthetic BT-A2 H768) x two policies
(retain/fresh) x 300 comparisons = 1,200 exact pairwise comparisons.

Observed wall-time ratios (baseline time divided by candidate time):
| Network | Retain | Fresh |
| --- | ---: | ---: |
| archived A1 H512 | 1.037x | 1.044x |
| synthetic A2 H768 | 0.993x | 1.051x |

Short bench samples on the lazy-only intermediate build varied markedly
across widths; no reliable cross-width speed claim. Host timings are noisy,
and none of these measurements use the production WDL15 net or Ryzen 5700X.
The results support correctness of the tested deterministic paths, not Elo
or guaranteed throughput gains. Time-based matches can differ.

## Owner-host gate

After the existing N5.1/N6 work has finished, build parent and candidate
with identical compiler flags, use the actual A0/B0 (and WDL15) networks,
repeat ABBA runs with an idle CPU, 1T and parallel workers.
Do not replace an active teacher. Profile label throughput for retain and
fresh separately; retain remains retain (do not change TT/history policy).
Only use the branch if there is repeatable wall-time improvement and the
normal search/SMP and independent quality gates pass.

Run the new checks using e.g.:
```sh
g++ -std=c++20 -O3 -march=x86-64-v3 -pthread -Isrc tests/test_n6_lazy_acc.cpp src/{position,movegen,see,eval,evaluator,nnue,sha256}.cpp -o test_n6_lazy_acc
./test_n6_lazy_acc NET.bnn < FENS.txt
python tests/test_n6_lazy_labels.py OLD_EXE NEW_EXE NET.bnn FENS.txt 100 40000
```
FENS.txt can be extracted from the already frozen diagnostic CSVs; never
use these holdout positions for training, selfplay seeding or selecting
network checkpoints. No release tag, deployment or new production label job.
