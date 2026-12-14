# N6 status (auto, 15 min)

Updated 2026-12-14 14:49:17 local

- CPU load now: 3 %; test/engine processes: none
- free disk C: 34.2 GiB; GPU util/mem/temp: 0 %, 2612 MiB, 43.54
- newest Codex acceptance files:
  - search-sprts\ContHist-N5.1-C_R2-3+0.03.pgn (12-14 13:20)
  - search-sprts\ContHist-N5.1-C_R2-3+0.03.jsonl (12-14 13:20)
  - search-sprts\Singular-N5.1-C_R2-3+0.03.pgn (12-14 11:15)
  - search-sprts\Singular-N5.1-C_R2-3+0.03.jsonl (12-14 11:15)

## Progress (maintained by Claude)
- 14:48 status-loop paused, 11 local status commits rebased onto remote (Codex commits 181c5fb, bcf53c0 kept), backup branch backup/status-commits-20261214.
- Mandate (14:46): Claude coordinates N6 acceptance until Tue evening. Plan: ContHist SPRT documentation -> CPU check -> 0.78 net on 504 suite (25k nodes + 12 ms) -> per-miss comparison vs H512 -> Stockfish/searchmoves diagnosis -> holdout + SPRT only if promising.
- Preserved: H512-25M vs N5.1 SPRT +52.6 Elo, H1 (documented 10:56).

No release, deployment, merge or strength claim beyond documented SPRTs. Lichess bot stays paused until N6-ACCEPTANCE.json is fully passing.
