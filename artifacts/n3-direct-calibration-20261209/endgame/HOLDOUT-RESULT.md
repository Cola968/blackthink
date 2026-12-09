# Independent targeted KQKN holdout

A deterministic seed (20261209) selected 12 legal positions with kings, White queen and Black knight; six White to move, six Black to move, zero halfmove clock. Positions sampled uniformly by four distinct squares and filtered to White WDL win and absolute DTZ 11–40, to avoid trivial immediate captures. This is a fixed, targeted synthetic set, NOT a broad representative endgame population or independent NNUE training-data contamination proof. No training or tuning was performed on them. FENs written before games in `n3-endgame-holdout-fens.json`.

Each position was played twice. First, frozen V11+verified N3 as White (20k nodes per move, 1 thread, 16 MB) against corrected offline DTZ defense. Second, both sides use the offline DTZ policy. Actual third repetition/100 halfmoves tournament convention, legal moves checked. All games ended within the 200-ply safety cap.

| White player | Wins | Draws | Losses | Median halfmoves |
|---|---:|---:|---:|---:|
| V11 + N3, 20k nodes/move | 1 | 11 | 0 | 100 |
| Offline DTZ policy | 12 | 0 | 0 | 23 |

N3's draws: ten 50-move, one insufficient material. The result supports a systematic weakness for this deliberately challenging material family and demonstrates a working offline tablebase remedy. It does NOT establish a general Elo effect, production integration, or root cause in a particular pruning/evaluation heuristic. The source engine/net and existing campaign remain unchanged.

Reproduce using same local tables and exact engine from the original calibration, `PYTHONPATH=... python tb_holdout.py`. PGNs, JSONL-style structured records and FENs are preserved. The policy is a narrow prototype, not a fully general UCI feature. Do not query online tablebases during play.
