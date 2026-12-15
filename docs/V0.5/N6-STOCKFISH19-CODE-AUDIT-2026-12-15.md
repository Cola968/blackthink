# N6: pinned Stockfish 19 search-code comparison and three isolated screens

## Scope and decision

RC1 source: `ce2c46a22b145a1c72c045e2d48e13d146b188cf`. All 31 downloaded RC1 source/test/fixture blobs matched their Git tree hashes before editing. Original RC1 search.cpp blob `fed52a209e32364d653ccf822126e1f19b1b17c2`. Stockfish **19** source: `edb0d9db6731067ec50ce619ff372b463bc4dd5d`, search.cpp blob `b7e6329ea778597578713948c5ada25aa030f`. Compared released code, not today's master. No third-party code or network weights imported; only general ideas with independently written implementation and conservatively chosen test parameters. Blackthink license remains undecided. Each patch is independent from RC1, default OFF, and recorded as an experiment, not merged into production source. No owner CPU/GPU, labeling, live bot or training job touched. No release or strength claim.

## Functional source comparison

| Domain | Blackthink RC1 | Stockfish 19 | Action |
|---|---|---|---|
| TT cutoffs and move history | search.cpp 413–420 returns score immediately. Quiet-history learning only at normal searched cutoffs (704–719). | search.cpp 874–889 uses history feedback on useful quiet TT fail-highs. | Implemented and tested independent TTQuietHist. |
| Quiet move ordering | search.cpp 168–188: hash, captures, killers, basic history; optional continuation history and conditional null-threat ordering. Actual official 504 gate uses defaults. | movepick.cpp 201–250 combines main/low-ply/pawn/continuation history and geometric danger from lower-valued pieces. | Tested independent cheap pawn-danger subset, not imported SF constants. |
| Futility fail-low estimates | search.cpp 588–598 skips quiet moves without retaining the optimistic pruning estimate; eventual TT upper uses strongest actually searched move. | search.cpp 1213–1224 can retain an estimated fail-low ceiling from skipped quiets. | Tested a separate returned/cached fail-low estimate, leaving actual move score/ordering unchanged in the node. |
| RFP | search.cpp 464–471: simple static score, fixed per-depth margin, optional king-pressure guard. | search.cpp 825–845, 995–1007: directional TT score substitution, improvement, correction/uncertainty and TT context; different fail-soft estimate. | Already tested local causal TT-RFP veto in previous isolated branch. Do not copy entire parameter table. |
| LMR and PVS | search.cpp 623–678: table by depth/move number, only late quiets, optional history/adaptive fractional reductions, reduced trial and re-search. | search.cpp 1157–1229, 1361–1423: more context-dependent depth, selective extension and re-search feedback. | Distinct policies; not proof of bug. Extensive previous blanket LMR experiments failed. |
| Qsearch | search.cpp 251–288: TT cut also in open window, raw stand-pat, prefilters negative SEE except exact mate. | search.cpp 1708–1759, 1786–1819: non-PV TT cutoff, corrected and directionally bounded static, selective tactical pruning with different margins. | PV guard, SEE, correction and rule50 already audited; previous broad experiments did not solve gate. |
| Repetition/TT context | search.cpp 65–80, tt.cpp 38–68: exact-past repetition and halfmove buckets, direct-mapped TT. | search.cpp 891–912, 1661–1667 and tt.cpp 168–175, 268–289: prospective repetition, contextual safeguards, 3 entries per cluster. | Known GHI witness; strict experimental fixes regressed existing endgames. TT clustering primarily speed/retention, not proven blunder cause at 128 MiB / 25k. |
| Root iterative deepening | search.cpp 825–853: aborted iteration discarded except initial-depth fallback. | search.cpp 403–449, 505–546: root move table persists information across aborts and protects against unsafe mate/loss conclusions. | Separate Codex transition-trace branch already handles diagnosis; case 464 below is a new fixed-depth/budget witness, not a production partial-iteration patch. |
| NNUE and evaluation | nnue.hpp 3, 24–60; evaluator.cpp 140–146: board/king-bucket feature transformer, H512 and one material-output head. | nnue_architecture.h 39–69: threat, piece-pair and king-related inputs; L1=1024, two 32-wide dense stages, separate output bucket stacks. evaluate.cpp additionally uses a complexity/material/halfmove adjustment. | Model expressivity differs, not merely number of labels. Existing N7 threat residual is an explicitly separate prototype; its untrained probe and overhead were rejected. |

Source links: [BT search](https://github.com/Cola968/blackthink/blob/ce2c46a22b145a1c72c045e2d48e13d146b188cf/src/search.cpp), [SF19 search](https://github.com/official-stockfish/Stockfish/blob/edb0d9db6731067ec50ce619ff372b463bc4dd5d/src/search.cpp), [SF19 movepick](https://github.com/official-stockfish/Stockfish/blob/edb0d9db6731067ec50ce619ff372b463bc4dd5d/src/movepick.cpp), [SF19 TT](https://github.com/official-stockfish/Stockfish/blob/edb0d9db6731067ec50ce619ff372b463bc4dd5d/src/tt.cpp), [SF19 NNUE architecture](https://github.com/official-stockfish/Stockfish/blob/edb0d9db6731067ec50ce619ff372b463bc4dd5d/src/nnue/nnue_architecture.h), [SF19 evaluation](https://github.com/official-stockfish/Stockfish/blob/edb0d9db6731067ec50ce619ff372b463bc4dd5d/src/evaluate.cpp).

## Experiments

- TTQuietHist: only legal noncapture/nonpromotion, noncheck, nonmate, lower/exact quiet TT fail-high; bounded half of existing history bonus; no cutoff score change, no extra search. Direct injected TT test confirms history +300 (depth 4), same score and 1 searched node, negative controls off/upper bound/illegal/capture/gravity-off.
- FutilityUpper: if a node fails low and a quiet was skipped by ordinary futility, retain the maximum of searched best and existing futility estimate in the returned/cached upper score. Preserve actual move/PV and prune predicate; no history/correction update from an invented searched result. Direct startpos shallow test at [500,501]: score +34→+110, same 2 nodes, upper-bound entry; no-prune and open-window controls exact. The estimate is a heuristic, not a mathematically proven minimax upper bound.
- PawnThreatOrder: order ordinary quiet moves by whether a minor/rook/queen escapes or enters geometrical opponent pawn attack; +/-768 history units chosen as a conservative independent test; no capture/TT/killer priority or LMR changes. Both colors, negative entry and file-wrap safeguards tested. No check-evasion or pin claim.

All three dedicated tests pass. Each independent patch passes `git apply --check` against RC1 source. Default-off candidate vs original exact parity in all 504 position tuples (move, last completed depth, seldepth, score, last completed nodes and PV). Baseline reproduced all 504 historical H512 moves. All three builds passed the existing search, perft, UCI and N6 correctness executables (default off; direct Linux compilation, not a complete CTest or strength test).

### Fixed-node results

Linux g++ 14.2.0, C++20 -O3 -march=native -DNDEBUG -pthread. Source RC1 pinned, no Windows PGO equivalence claimed. H512 reconstructed from original best.pt tensors using the documented quantization/header/payload rule; resulting **entire file** SHA256 matches the official H512 hash `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`. Checkpoint SHA256 `25bc6b96c848829d83b64f56fe261f121914b9601d3048b009d2ebd43b3c15ee`. No new training. One thread, hash128 MiB, overhead zero, OwnBook off, ucinewgame before each position, go nodes 25000. Official ordered FENs taken directly from RC1 gate report, not from a guessed CSV byte representation. Reference and cached move verdicts from same official suite SHA256 `a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76` and judge SHA256 `45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0`. Cache: [original RC1 25k/12ms](https://github.com/Cola968/blackthink/blob/39496b80c6b5ac6dbda1017e9f61889576cb691d/docs/V0.5/artifacts/n6-rc1/dev-504-A-A0-rc1.json) and [SEE-off 25k/12ms](https://github.com/Cola968/blackthink/blob/39496b80c6b5ac6dbda1017e9f61889576cb691d/docs/V0.5/artifacts/n6-common9/dev-504-A0-seeprune0.json), both networks' exact FEN/move verdicts. Conflicting/unavailable verdicts remain unknown. No official Stockfish executable run or new official labels here, no 515/12ms candidate test, no sealed holdout, no SPRT.

| Independent arm | Known gross | Unknown | Possible gross range (from cache only) | Changed moves | Known rescues | Known new |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| RC1 | 24 | 0 | 24 | 0 | — | — |
| TTQuietHist=1 | 22 | 12 | 22–34 | 26 | 180 | 182,464 |
| FutilityUpper=1 | 23 | 3 | 23–26 | 8 | 138,180 | 464 |
| PawnThreatOrder=1 | 22 | 24 | 22–46 | 46 | 318 | 182,464 |

Never present unknown as correct. All three known lower bounds already fail <=8. New known regressions; no activation. Output files include all 504 paired fixed-node tuples and cached verdicts, plus a replay script to recompute parity.

Binary SHA256:
- baseline 1d9b96fca7f85225bd004063a3ba28053144d732761c157b12649717e6b47f76
- TTQuietHist cbc117369cc93d9cc2ee054d8605856da4013d2556cbe6729d5ca147160131cf
- FutilityUpper 63360a2f6a425d8f8f1e16e6dd4ef79c3659503ca370569f8648d21e770e813a
- PawnThreatOrder b7413bd14015d8017dd5afcf93977443eeeee13638c1f9056cf20cd4652889ae

## Most useful new evidence: case 464, completed-depth cliff

FEN `8/5b2/8/p3P1kp/1pK2p2/3B4/P4PP1/8 w - - 2 51`. Official cached loss for c4b5=3 cp (non-gross), c4c5=181 cp (gross). All three independent modifications give exactly the same new bad 25k move. At fixed depth 9 **all four** select c4c5 (-95 cp). At fixed depth 10 **all four** select c4b5 (-41 cp). At 30k nodes all four choose c4b5. Direct UCI fresh search probes across 12k,16k,20k,25k,28k,30k,35k,50k,100k and depth 9/10 recorded in case464-budget.tsv.

| Arm | Last completed d9 nodes | d10 completion nodes | d10 relative to 25k |
| --- | ---: | ---: | ---: |
| RC1 | 16976 | 24835 | 165 below |
| TTQuietHist | 16792 | 25039 | 39 above |
| FutilityUpper | 17253 | 25652 | 652 above |
| PawnThreatOrder | 16991 | 25060 | 60 above |

This directly establishes the immediate cause of this **particular** new regression: the changed policy needs slightly more search nodes for the next exact completed iteration. It is not a new NNUE failure; the same pinned network is used. It is not a proof of the root-window cause of other positions, nor that all 24 original errors are iteration cliffs. No reason to special-case the FEN, alter a test budget after seeing results, or adopt an unproven partial-iteration policy. Next diagnostic should report per-iteration move/score and completion threshold distributions, fixed-depth checks alongside fixed-node and fixed-time checks, and compare SF19 at identical constraints after host labeling. Existing Codex transition logger should be the common interface.

## Reproduction and follow-up

Every patch is standalone from RC1; apply only one before building, never stack them on a shared working branch. From the RC1 working tree, use `git apply --check <patch>`, then `git apply <patch>`, build with original compiler flags and run dedicated test. The portable screen helper takes the baseline, candidate, exact H512 file, official report, optional same-judge cache, and UCI option. It records full output and refuses non-parity. Current experiment screens originally used equivalent direct UCI harnesses; the packaged helper was syntax-checked, not itself rerun on all 504. Do not start official Stockfish candidate run on owner hardware before labeling releases CPU. After labeling, use Stockfish 19 unrestricted strength and the identical judge conditions; record full 504 and 515 at 25k/12ms plus depth, loss severity and exact gross-case overlap. Add matched fixed depth and budget ladder for suspect root transitions. No code change in main or production.
