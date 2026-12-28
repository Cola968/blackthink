# Gate 1: Bug-Audit (28.12.2026, ausgefuehrt von Claude auf Anweisung des Owners; laut Reihenfolge war Codex vorgesehen)
HEAD verifiziert: 39f631be163c849088ffe4aa9b77fdf59b7fd0fe; Suchquellen (src/) unveraendert. Test: tests/test_audit_findings.cpp.

| Nr | Befund (docs/audit/search-20261226) | Ergebnis am echten Quellcode | In MAX-A2 aktiv |
|---|---|---|---|
| 1 | HistPrune ohne Schach-/Matt-Ausnahme | REPRODUZIERT: Matt in 1 wird uebersehen (Score 31998 -> -948) | ja |
| 2 | QStaleLazy bewertet Patt per Stand-Pat | REPRODUZIERT (0 -> -525) | nein |
| 3 | LiteLegal: Reverse-Futility in Pattstellung | REPRODUZIERT (0 -> -605) | nein |
| 4 | minor_index verliert Laeufer auf h8 | REPRODUZIERT | nein (CorrHist aus) |
| 5 | IIR kuerzt die Wurzelsuche ohne Hashzug | REPRODUZIERT (Tiefe 4 -> 3) | ja, nur Sonderfall |

Teacher-Korrektheit
- tests/test_nnue_datagen_native.py mit Build aus 39f631be: nativer Generator byte-gleich zum Python/UCI-Generator, auch nach Resume (2/2 ok).
- src/selfplay_main.cpp nutzt Standard-Suchparameter (HistPrune aus) und fuehrt die Partiehistorie mit.
- Generator der lokalen Datenkette (gen2-native bt_selfplay.exe) hat SHA a020c018..., wie in den run.json der Generationen.
- NICHT geprueft: Lauf mit geladenem Netz; das historische Binary a020c018 selbst gegen UCI; Nachbewertungen (Relabel) ohne Partiehistorie.

Folgen: keine Aenderung an der Referenz MAX-A2 (bleibt eingefroren). Befund 1 ist der erste Suchkandidat der Kampagne;
PR #61 enthaelt dafuer HistPruneSafe (Standard aus), Regressionstest bestanden; sein Zeittest ist unvollstaendig (807/3000 Paare).
Vorschlag: Gate 1 PASS. Abnahme durch den Owner steht aus.
