# N6 status (auto, 15 min)

Updated 2026-12-14 16:04:38 local

- CPU load now: 3 %; test/engine processes: none
- free disk C: 34.0 GiB; GPU util/mem/temp: 3 %, 2694 MiB, 43.64
- newest Codex acceptance files:
  - search-sprts\ContHist-N5.1-C_R2-3+0.03.pgn (12-14 13:20)
  - search-sprts\ContHist-N5.1-C_R2-3+0.03.jsonl (12-14 13:20)
  - search-sprts\Singular-N5.1-C_R2-3+0.03.pgn (12-14 11:15)
  - search-sprts\Singular-N5.1-C_R2-3+0.03.jsonl (12-14 11:15)

## Progress (maintained by Claude)
- 14:48 status-loop paused, 11 local status commits rebased onto remote (Codex commits 181c5fb, bcf53c0 kept), backup branch backup/status-commits-20261214.
- Mandate (14:46): Claude coordinates N6 acceptance until Tue evening. Plan: ContHist SPRT documentation -> CPU check -> 0.78 net on 504 suite (25k nodes + 12 ms) -> per-miss comparison vs H512 -> Stockfish/searchmoves diagnosis -> holdout + SPRT only if promising.
- Preserved: H512-25M vs N5.1 SPRT +52.6 Elo, H1 (documented 10:56).
- 14:52 status loop fixed (push failures logged, auto pull --rebase) and verified: push ok 14:49. ContHist documented: 400/400 pairs, âˆ’2.6 Elo [âˆ’17.7,+12.5], LLR âˆ’1.28 â†’ INCONCLUSIVE, not adopted. H512 SPRT +52.6 H1 (213 pairs) preserved.
- 14:55 CPU check: load 3 %, no fastchess/stockfish/selfplay/candidate process â†’ Claude owns CPU exclusively (diagnosis slot). STARTED: 504 dev suite, arms A (N5.1), A0 (H512), B0 (H512Ã—0.78), 25k nodes then 12 ms, Stockfish judge, same tool/options as Codex (bt-n6 tools/n6_quality_gate.py, suite sha a5cf5878â€¦). Log n6pilot/quality-s078/run.log.
- 15:00 Bewertungsraster des Owners fÃ¼r das 0,78-Ergebnis (vor Ergebnis festgehalten, 25k-Knoten-Budget, grobe Patzer auf 504): â‰¥25 Kalibrierung allein reicht nicht; 19â€“24 kleine Verbesserung; 12â€“18 deutlicher Fortschritt; 9â€“11 Ziel fast erreicht; 0â€“8 stellungsbezogenes QualitÃ¤tsziel erreicht. Raster ist Einordnung, keine Vorhersage; SpielstÃ¤rke separat zu bestÃ¤tigen. Ich werte beide Budgets (25k und 12 ms) mit demselben Raster und nenne beide.
- 15:55 504-Test fertig (Lauf endete 14:57, von mir erst 15:50 ausgewertet): grobe Patzer N5.1 18/16, H512 25/24, H512Ã—0,78 19/20 (25k / 12 ms). Einordnung: kleine Verbesserung (19â€“24), Ziel â‰¤8 nicht erreicht; B0 vs A0 gerettet 8/neu 2 (25k), 7/3 (12 ms), nicht signifikant. VerÃ¶ffentlicht in N6-H512-S078-QUALITY-2026-12-14.md. NÃ¤chster Schritt: Stockfish/Searchmoves-Diagnose.

No release, deployment, merge or strength claim beyond documented SPRTs. Lichess bot stays paused until N6-ACCEPTANCE.json is fully passing.
