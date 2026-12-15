# N6 root-candidate experiment — independent validation

Base RC: b8f81da1b15b64b0ee090a3c8c7845e9f0a51e28. Tested engine source: PR #46 head a841bbfaa578243c3a33eaf99f0150d5009f6146 (later commits only amend screen/evidence). Linux GCC 14.2, manual C++20 -O3 -DNDEBUG -pthread build; 1 thread, 8 MiB hash, cold ucinewgame each position, default search parameters. N1 from nets/blackthink-n1.bnn, not production H512. No user CPU/GPU used.

SHA-256:
- base binary: 72dbf61707e7b14d4d3a87724a09ad6004997e07e51ef0c35b40d93dfa95990d
- candidate binary: c2024f5132f65c621d2415ff84155a90e66c866def606be859d7d61bb7511d4f
- N1 net: 08606ae2a3f8d11075d1ad64b372cf549abd37a4b64d4baa3a6bac51a6753913
- full dev CSV: 34d56200d7bbaaa191011eb5a4b094e1dad84aefabb93f40abd02aae82a7d692

## Results

| Nodes | Positions | Full default-off result mismatches | On bestmove changes |
|---:|---:|---:|---:|
| 2,000 | 504 | 0 | 51 |
| 25,000 | 504 | 0 | 94 |

Full comparison includes bestmove, reported score, last completed depth, last completed nodes and PV (not wall clock). 25k runs were split at index 100; the combined CSV verifies the exact original FEN/order. Mean completed depth 7.43452 -> 7.43849; 69 positions deeper, 68 shallower. Changed moves by category: king 28, strategy 25, convert 20, quiet defence 9, draw defence 9, tactics 3.

All eight compiled test programs passed: n6_root_candidate, n6_diagnostics, n6_correctness, perft, search, uci, nnue_kb and futility_check. Existing futility_check needed -include sstream under GCC 14 (its private/public test macro otherwise conflicts with standard headers). Classical bench depth 5 is 34,256 nodes on both binaries. No comparable time/NPS claim.

The first four changed moves in the first 25 positions were forced separately at 250k nodes with the N1 baseline: candidate-minus-base scores -8, -2, -9, -2 cp. This is not an independent evaluator.

Only four of 94 changed move pairs have both moves covered by the existing independent H512 audit cache (commit 650d720546abbbe117964a76bcbd85034bb94ddd, N6-independent-screen-25k-2026-12-14.csv; same suite blob 745e10ef0db6925ba8cc784ba023760d68df5a18):

| Index | Baseline move | On move | Official cached loss base/on | SF11 loss base/on |
|---:|---|---|---|---|
| 128 | g1d4 | c2d2 | 0/0 | 0/0 |
| 302 | e8e5 | g7g5 | 0/230 | 82/68 |
| 304 | e7f5 | e6f4 | 0/0 | 113/0 |
| 307 | b1e1 | b1f1 | 84/0 | 249/141 |

Official cache and SF11 differ materially at index 302. Sparse coverage, old N1 net and disagreement make this unsuitable for strength conclusions. No estimate of Elo, no claim of fewer blunders. Keep candidate off. The two-hint cap and 24cp window were prechosen engineering hypotheses, not optimized parameters.

## Next gate

On a released independent CPU slot with exact H512 net and production recipe, run the screen with --switch RootCandidateHistory --nodes 25000 and fresh output. Compare the full dev suite and independent 515-position holdout under the established 500k Stockfish judging procedure. Then run time-based gate and paired non-inferiority/strength SPRT. Only separately screen RFPReturnDamp (PR #47) with the same procedure; do not combine first. Use DiagNoTTCut/DiagNoLMR to recheck the causal ablations. The full graph-history interaction problem and in-tree Syzygy are not solved by either PR.
