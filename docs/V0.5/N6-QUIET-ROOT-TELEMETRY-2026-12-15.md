# N6 quiet-root coverage: independent analysis and opt-in diagnostic

Source for new telemetry: frozen RC1 commit 6cdd275a742537aa11213a1e0543495b8921e351. RootTrace defaults to zero. This changes neither the reduction formula nor move scores, and emits only for untimed fixed-node searches on the main thread. Run with Threads=1, fresh processes, exact frozen UCI options and original H512 network hash (not provided in this isolated workspace). Do not use timed measurements with tracing. No production config changes.

## Existing evidence

- Selected official H512 dev failures: 25 A0 rows from Claude's nolmr.json and analysis.json; 21 reference moves classified quiet (non-capture/non-promotion, including quiet checks), all 25 raw trace replays reported parity. Using last initial_search event at or below last completed depth (may be a failed aspiration attempt): among 21 quiet moves, 7 top-five, median rank 7, 14 reduced, 6 reduced by >=2, 17 reduced at least once. Ranks are 1-based. These traces lack per-root spent nodes.
- Six late/strongly reduced cases: 138 rank 36 r2; 169 rank 19 r2; 209 rank 17 r2; 212 rank 28 r2; 312 rank 41 r2; 348 rank 26 r2. Not all 25 remain gross in the diagnostic judge: quiet case 212=143cp and 295=61cp. Among 19 quiet diagnostic losses >=150cp, NoLMR restores reference moves in only 302 and 318; 196 is missing a judged alternative. No strongly reduced case is rescued by matching the reference alone. Do not equate exact reference move recovery with gross-error recovery where other moves may be acceptable.
- Four prior real-game fixed-500k traces: ref shares 24.9602%, 0.9392%, 0.5528%, 11.579% respectively (short-023/35, short-077/29, short-077/73, short-097/112). At 077/73 reference b4b5 takes 2764 nodes versus e3d4 195855; last completed depth 15, observed rank 13, r2. At 097/112 reference b2c3 rank 7 r0, 57895 nodes; the competing e5d3 gets 285823, despite no root reduction of the reference. These are selected examples, not population estimates.
- Two 100k case traces: 500-268 h6h5 rank 33 r3 in final interrupted attempt; 27463 total, of which 26851 belong to that interrupted attempt; reference not selected. 500-363 g6g5 rank 1 r0 in final interrupted attempt, 69838 nodes, reference selected. This distinguishes total effort from effort completed before the deadline.
- Manifest contains all 25 dev cases and all 55 distinct practical cases published in 770-confirmation checkpoint (53 quiet per source classification); later aggregate report mentions 58, but three extra rows are not present in the retrieved checkpoint. 80 case records are not a holdout. The practical records contain FENs, not complete game move history; use matching original PGN position commands for exact history-sensitive repetition/TT comparisons.

## BadCaptOrder=2 formal status

The independent frozen 504 screen has 19 known candidate gross, 29 unknown. Six of these FEN/candidate pairs were also scored by the original SF19 binary in other calibration studies, but reference values/settings differ. Cross-reference only (not official completion): 149 e6c4 loss 522, 175 e4g6 loss 0, 182 f6h7 loss 218, 336 f6f5 loss 0, 420 e3e4 loss 0, 469 g4h5 loss 158. In 469 the other reference -18 vs original -37 would shift 158 to 139 cp if the forced score were identical; it changes the 150cp classification. Do not merge divergent reference contexts. Official frozen result remains 19-48/504, compared with base 25/504; exact judge missing. No official new result or Elo claim.

## Run

Use `tools/n6_quiet_root_trace.py` with `docs/V0.5/artifacts/N6-QUIET-ROOT-MANIFEST.jsonl`. Pass exact RC1 options as JSON, original H512 sha256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9, original hash MB, and working RC1 diagnostic binary. Start with --suite dev --budgets 25000 --arms 0,2. Then practical cases at 100k and 500k; add 2M only for persistent failures. Each case/arm/budget has an independent engine process, exact options, network-load check and SHA256 record. Do not run during active user CPU jobs.

The logger records order score, quiet/check, history, initial reduction, initial and final returned score (bounds, never assumed exact), per-child nodes, LMR confirmation/PV re-search counts, and aspiration attempts with statuses complete/fail-high/fail-low/stop. The runner reports budget fraction AND actual fraction, completed-child node totals, last successful iteration rank, first visit and stop status. Unvisited moves remain null for rank/reduction. All attempted subtree nodes are counted, including incomplete search. A child's completion alone does not mean aspiration iteration completed. Do not infer direct causality from node shares.

## Decision after exact data

1. Confirm BadCaptOrder=2 with the same original judge; test alone on RC1 before combinations.
2. Compare root rank, history score, first-visit time in nodes, initial r, confirmation rate, and gross-error transitions; separately compare quiet positions with good early coverage and those with late/starved coverage.
3. Only test a narrowly targeted LMR candidate if evidence shows the initial reduced child falsely rejects reference moves. The six cases with rank >=17 contradict a blanket policy restricted to the first 3-5 moves. Do not automatically boost CorrHist in ordering: correction history adjusts static evaluation, not a learned move preference.
4. Require the original <=8/504 quality gate and positive independent evidence; do not train on or optimize directly against the final holdout. No strength result from telemetry.

## Local technical validation

Compiled with g++ 14.2.0 C++20 -O3 -DNDEBUG -pthread. N1 network SHA256 08606ae2a3f8d11075d1ad64b372cf549abd37a4b64d4baa3a6bac51a6753913. On 6 FENs at 3k and 25k (12 paired comparisons, 36 engine launches), original RC1 binary, diagnostic binary with RootTrace=0, and RootTrace=1 have identical completed depth, seldepth, score, nodes, PV and bestmove/ponder. RootTrace=0 emitted no trace, RootTrace=1 parsed and passed node-budget accounting. Synthetic parser checks for interrupted search, missing reference, missing final telemetry and overrun passed. Threads 1, Hash 32MB, BadCaptOrder=0, default remaining options. This is a technical N1 smoke test, not H512 parity or search-strength qualification. The original Stockfish-19 judge and H512 network remain unavailable.
