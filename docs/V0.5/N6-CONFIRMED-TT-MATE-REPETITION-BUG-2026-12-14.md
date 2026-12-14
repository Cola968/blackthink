# N6 confirmed false mate due to history-dependent TT reuse (2026-12-14)

**Confirmed production-search bug** in frozen match source 4e362dbc7bc46daf894ace680e2f42e33888a8b1 / H512 SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9. The original game 41 (Weiss 1.0, black ply 124) chose 62...Qc1 in 0.460 ms with 2022 ms left; White could claim repetition by Re4, draw. 62...Qxf3+ is a genuine mate in 3; independently checked via legal-move enumeration to five plies with draw-claim awareness. Cold search with the full history and original time allocation finds it in ~689 nodes. Warm replay beginning at ply 10 and ply 106 reproduced the erroneous move and false mate-in-five score (54 nodes), while shorter histories often found the correct move.

## Exact causal reproduction
1. Load post-Qc1 FEN without game history: `8/8/8/3q4/7P/k1r2P2/4RK2/2q5 w - - 10 63`. Search depth 4 in same process, creating a cached mate bound (without earlier repetitions).
2. Load `position fen 8/8/8/3q4/4R2P/k1r2P2/5K2/2q5 b - - 3 59 moves c1b2 e4e2 b2c1 e2e4 c1b2 e4e2`. Go wtime 501 btime 2022 winc 100 binc 100, Move Overhead 20, 1 thread, 64MB hash, original match options.
3. Exact frozen original: depth 1, mate 5, 90 nodes, bestmove b2c1 (wrong); after Clear Hash: depth 2, mate 3, 645 nodes, d5f3.
4. Instrumentation reproduces cut at search.cpp:231–235 in qsearch, ply 1: `QTT-MATE ts=-31991 bound=3 depth=4 hm=10 gen=1 fen=8/8/8/3q4/7P/k1r2P2/4RK2/2q5 w - - 10 63`. TT key includes board and halfmove bucket, not repetition context. Existing repetition check sees current position only; cached proof skips the opponent's drawing reply. Early exit at search.cpp:834 accepts mate at depth 1. Fixed depth 2 without early time exit finds correct move.
5. Local **qsearch-only diagnostic guard** rejects TT mate-score cutoffs at reversible-halfmove >0, keeps TT move ordering. It passes exact regression: depth 2, mate 3, 390 nodes. Existing test_search passes completely including mate-in-16 zugzwang. Broader qsearch+negamax guard also passes the focused test (397 nodes) but regresses existing zugzwang mate test (draw score); do NOT take broader variant. Original test_search passes. Broad candidate futility check passes; q-only full suite, NPS, SPRT, Windows still unverified. test_n5_search_context.cpp did not compile against the frozen header (legacy static field references); not certified. Use proposed patch only as isolated candidate; this is not a complete graph-history-interaction solution or proof of general mate correctness.

## Other missed mate, game 31 (Weiss 1.3)
Root FEN `8/8/r7/8/8/5b2/1K1k4/1R6 b - - 63 126`. At original clock ~1334 ms, Blackthink reproduces 126...Bd5. Same move at 25k, 100k and 500k nodes; at 2M chooses 126...Bd1 (bishop sacrifice leading to K+R vs K), positive cp rather than proven mate. Full history and fresh FEN agree, unlike the mate-in-three TT bug. Search-budget/endgame-conversion issue; no demonstrated shared cause. No tablebases in match. Keep separate.

## Next steps
Codex: port focused regression before changing code; inspect both qsearch and main TT reuse history dependency, prefer minimal candidate, ensure no false mate early stop, confirm existing search tests, mate/rep/50-move, NNUE parity, 504 gate, NPS, Windows, independent matched SPRT. Do not blanket-disable main TT mate reuse (observed regression) or clear hash every turn in production. Claude: keep network frozen; no retraining for this bug. No change to main, live bot, user's local CPU or locked acceptance rules. All files here are isolated research artifacts.

- [Regression](artifacts/N6-mate-repetition-regression-2026-12-14.py)
- [Experimental qsearch-only patch](artifacts/N6-qsearch-mate-guard-experimental-2026-12-14.patch)
- [TT probe traces](artifacts/N6-mate-repetition-probe-2026-12-14.jsonl)
- [Budget reproductions](artifacts/N6-mate-reproduction-budget-2026-12-14.jsonl)
