# Gen13 Datenpaket (Stand 2026-12-19 22:12) – Abschluss und Konsistenzprüfung
Teacher/Selfplay-Netz: Champion **c0 (Gen12, provisorisch)** `h512-a12c0.bnn` sha256 `5bec482b2f0fa3947e8c8d66f49cdd499beb351e9f28ed95884e6ddee329109b`; Engine `bt_selfplay.exe` `a020c018…`; 12 Worker, 2500 Knoten, Seed 20261233, 10 % Validierung.
**Ergebnis: Datenpaket fertig (QC exit 0 um 22:03:53, Paketbau abgeschlossen), kein Fehler.**
| Größe | Wert |
|---|---|
| Partien (verschiedene Spielindizes, Ziel 200 000) | 200 000 (Selfplay endete mit 200 916 Zeilen, siehe unten) |
| Positionen in vollständigen Blöcken | 12 904 751 |
| Training | 11 330 669 Zeilen (verworfen: 278 839 ausgeschlossen/Duplikat) |
| Validierung | 1 274 935 Zeilen (verworfen: 20 308) |
| Verworfen gesamt | 299 147 (Duplikatanteil 2,4 %; Ausschluss = Holdout-/Duplikatschlüssel `0402f32f…`) |
| Score-Verteilung | |score| Median 217, 28,7 % <100, 16,7 % >600, Mittel −0,4 |
Pakete: `gen2-run/pack-auto-13` (roh), `pack-auto-13-q` (QC, manifest status "quarantine-not-D1-D6-approved" = Standardstatus), `pack-auto-13-train`, `pack-auto-13-train-p4` (Trainingspack, je mit `manifest.json`; Split-SHA train `084920664c91…`, validation `5b4b91d217e9…`).
## Konsistenz nach dem Neustart 21:18
Der Watchdog startete den Orchestrator um 21:18:37 neu (Ursache des Todes unbekannt, Log ohne Fehler); der Selfplay wurde fortgesetzt. Geprüft (Dateiebene, ohne neue Analyse):
- 408 vollständige Blöcke: **200 000 Partien, 12 904 751 Positionen = exakt die QC-Gesamtzeilen (11 330 669 + 1 274 935 + 299 147)**; kein fehlender und kein doppelter Spielindex.
- 12 Verzeichnisse `block-N.partial` (1 437 Partien, 151 680 Positionen) stammen aus dem unterbrochenen Lauf; sie stehen **nicht** im QC-Manifest (816 Quellen = 408 Blöcke × 2, alle sha256 verschieden) und gingen nicht in das Paket. Die Differenz Zeilen 201 437 gegenüber 200 000 Partien in `games.tsv` sind genau diese Partial-Blöcke. Zähler und tatsächlich verwendete Daten stimmen überein.
## Training
Gen13-c0-Training (`gen2-run/h512-a13c0`) startete 22:04 (Tagesbetrieb), wurde 22:06 auf Wunsch des Eigentümers (laut) per Duty 0 in Schritt ~2450 angehalten (`auto/train_duty.json`); es läuft erst nach dem Release-Prüfblock weiter. Rezept laut Orchestrator: epochs 12, lr 3e-4, prev 1; Trainingsabschluss, Export, Netz-Hash und Tests folgen nach der Freigabe.
