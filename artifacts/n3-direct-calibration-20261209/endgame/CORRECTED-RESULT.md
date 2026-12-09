# Corrected endgame regression protocol

This supersedes `OFFLINE-RESULT.md`'s original fixed-node tests. The original Python `claim_draw=True` adjudication ended games before a third board occurrence or 100 halfmoves whenever such a draw might be claimable on a hypothetical next move. This also affected the DTZ defender's move scoring. An intermediate correction to the adjudicator alone produced a 100k win but still used the flawed defense policy; do not treat that intermediate as a valid regression result.

The corrected scripts use actual position occurrence and actual 100 plies, and the same rule in the DTZ move scoring and match loop. `tb_prototype_corrected.py` and `tb_actual_repetition.py` show the complete code. All tests begin at the exact same FEN, Blackthink uses the verified frozen V11 binary and N3 net, 16 MB Hash and one thread. The policy is a narrow tablebase prototype, not an unrestricted engine integration.

| White player | Nodes per move | Result | Halfmoves since promotion |
|---|---:|---|---:|
| V11 + N3 | 4,000 | draw (insufficient material) | 101 |
| V11 + N3 | 20,000 | draw (actual 50-move rule) | 100 |
| V11 + N3 | 100,000 | draw (actual 50-move rule) | 100 |
| offline tablebase prototype | n/a | checkmate (White wins) | 30 |

Evidence: `n3-endgame-actual-repetition.json`, three PGNs and `n3-endgame-offline-corrected.pgn`. The offline tablebase files/hashes and download links are unchanged. This establishes conversion failure in this fixture and a valid offline solution; it does not establish a general Elo gain, a full tablebase integration, or a cause in any specific NNUE/search component. No production modification.
