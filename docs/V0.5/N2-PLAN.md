# Blackthink V0.5 N2 — vorregistrierter Laufplan

Registriert: 2026-12-08, vor Start der N2-Datengenerierung und des GPU-Trainings. Arbeitsbranch: `codex/nnue-v05-windows`; keine Änderungen an `main` oder `claude/*`.

## Ausgangslage und Gates

Claudes N1-Abnahmebericht ist `claude/nnue-v05` bei Commit `7c498169f88657531d08e242c02241b48cde389f` (`docs/V0.5/N1-RESULTS.md`). Claude meldete für seinen N1 D5 FAIL (4 doppelte Train-Positionen), Q3 FAIL (8,2 cp mittlerer Fehler), Lernkurvenverbesserung 50→100 % von 21,8 % und deshalb keine Skalierung. Diese Resultate bleiben so dokumentiert.

Codex' unabhängige N1-Daten/Netz-Basis unterscheidet sich und hat D1–D5 und Q1–Q3 bestanden (Details/Prüfsummen: `N1-REPORT.md`). QAT H=128: Export SHA-256 `5ff906d65d610a81e4cc643c652a574ea010d68e3ec7abb53ca6e3cf47d355dd`; Init-Checkpoint `selected-qat-best/checkpoint.pt`, SHA-256 `4262b9589b59b803dca08504c37f905b822f8d097b4e62b15f9139514bf21c3a`.

Die Skalierung wurde vor N2 zusätzlich unabhängig auf diesem N1-Pack (gleiche eingefrorene Validierung, QAT, H=128, Seed 1, LR 0,001, WD 0,1, Batch 1024, 60 Epochen, CPU, zwei Threads) geprüft. Train-Stichproben nach `position_id`-Hashshard, keine Validierungsdaten im Training:

| Train-Anteil | Train-Zeilen | beste Validierungs-MSE (Epoch) |
|---|---:|---:|
| 25 % | 38.021 | 0,00303248 (34) |
| 50 % | 76.531 | 0,00244648 (18) |
| 100 % | 152.539 | 0,00219318 (9) |

50→100 % Verbesserung: 10,35 % (Gate ≥5 %); 25→50 %: 19,31 %. Damit bestehen die drei vorgeschalteten Gates auf Codex' N1-Basis: D1–D5 PASS, Q1–Q3 PASS und Skalierung PASS. Der N1-SPRT gegen den lokal neu gebauten SEEQ blieb INCONCLUSIVE; das ist kein bestätigter Vorteil und wird nicht als Skalierungsgate umgedeutet.

## N2-Daten

- Ziel: mindestens 1.000.000 gefilterte Positionen; keine nachträgliche Kürzung. Trainings- und Validierungssplit bleiben auf Spielebene getrennt, 10 % Validierung, 8 Hashshards.
- Generator: eingefrorenes SEEQ-Binary aus Quellcommit `8b3ed66a83bcc50960bb40589b2a62865c8a02c1`, Binary SHA-256 `6d6aadb3f891471f73dcc307e6b461f17f1e87a4812b03ca2d669c30c0767633`; eigener Labelmodus, kein Teacher.
- Seed 4242002; 2.000 Suchknoten; Hash 16 MiB; 8 CPU-Worker mit einem Engine-Thread je Worker; 8 zufällige Anfangshalbzüge; max. 300 Halbzüge.
- Sampling alle 3 Halbzüge (Änderung gegenüber N1 `every 4`, vorab festgehalten), um beide Seiten am Zug zu erfassen; N1 every-4 lieferte ausschließlich Weiß-am-Zug.
- Export: `|score| ≤1000 cp`, kein Check, keine taktische beste Antwort, Mate und unvollständige Suchen ausschließen, positionenweit deduplizieren, WDL aus Self-Play-Ergebnis. Export schließt die vereinigten N1- und N2-Evaluationsöffnungen aus: `evaluation-openings-excluded.txt`, SHA-256 `83840889c6a5e5fbed6d324c5ac2b1019f07ee1848038dfb2ca9cca4787a6a1a`.
- Vor GPU-Training müssen Datenexport und BTDATA-Pack D1–D5 erneut bestehen. Bei Gatefehler startet kein Million-Positions-GPU-Training.

## N2-Training

Ein einziger GPU-Prozess auf der lokalen RTX 4070, erst nach bestandenem N2-D1–D5-Pack-Gate. Kein parallel laufendes GPU-Training oder GPU-Benchmark. Modellstart aus dem obigen QAT-Checkpoint; nur Modellgewichte werden geladen, AdamW-Optimierer und Lernratenschedule sind für N2 neu.

Vorregistrierte Einstellung: BT-A1 H=128, QAT an, Batch 16.384, 40 Epochen, AdamW, LR 0,0001, weight decay 0,1, WDL-Lambda 0, cosine bis 1 % LR, Seed 2, deterministische CUDA-Algorithmen. Das niedrigste Validierungs-loss wählt den Exportcheckpoint. Warmstart- und Best-Checkpoint-Funktionen erhalten Regressionstests und werden vor dem N2-Datenlauf mit vollständigem CTest geprüft.

Nach Training: Q1 Engine lädt BTNN; Q2 exakt gleiche integer cp-Werte in Python- und Engine-Referenz auf Prüfsätzen; Q3 mittlerer Float/Quant-Fehler ≤5 cp und Maximum ≤60 cp auf der eingefrorenen N2-Validierung. Bei Q-Gatefehler keine Spielstärkefreigabe.

## Spielstärkemessung

Kandidat: unverändertes Windows-Release-Binary SHA-256 `8d4bf738d1f8bdb8d64c548755b98fb14cd3837672e98d9b600f39316a9236fc`, N2 `EvalFile`. Referenz: lokal neu gebautes SEEQ aus `8b3ed66a83bcc50960bb40589b2a62865c8a02c1`, SHA-256 `6d6aadb3f891471f73dcc307e6b461f17f1e87a4812b03ca2d669c30c0767633`. Der im Claude-N1-Plan notierte Originalbinary-Hash `8e54ebef…f9dff7` ist lokal nicht vorhanden; daher werden die Resultate ausdrücklich nur relativ zu diesem reproduzierten Ersatzbinary berichtet, nicht als CCRL-Wert.

Für jeden Zeitmodus separat 100 Eröffnungspaare (200 Partien), dieselben ersten 100 Zeilen der eingefrorenen Bestätigungs-Eröffnungssuite `balanced_8ply_confirm_exact.txt` (SHA-256 `49149042d7f06dabc386b83a3ab148b924fc15b8b438a123b433e2341bb73ca8`), jeweils beide Farben. Zeitmodi: 1+0,01; 3+0,03; 10+0,1. Ein Thread je Engine, Hash 128 MiB, Ponder aus, drei gleichzeitige Partien (concurrency 3, wie beim N1-SPRT); feste Paarzahl ohne SPRT-Frühstopp. Ergebnisse je Zeitmodus separat: W/D/L, Pentanomial, relative Elo auf 0,1, 95-%-KI, Forfeits, Latenz/Laufzeit. Öffnungspaare sind über Zeitmodi wiederverwendet; diese drei Schätzungen werden deshalb nicht als statistisch unabhängig gepoolt.

Alle Rohdaten, Packs, Checksums, QAT- und Trainings-Checkpoints, Exportreport, PGNs, Zustandsdateien, Testprotokolle und Konfigurationen bleiben unter `outputs/n2-2026-12-08`; nur Code und kompakte Berichte/Checksummen gehen auf den Codex-Auditbranch.

## Vorlaufamendment vor dem Hauptlauf

Der erste Aufruf übergab 45.000 Aufgaben in einem Batch und zeigte nach 2 Minuten keine abgeschlossene Partie. Es wurde ohne beendete Spiele abgebrochen. Der Worker-Driver begrenzt jetzt die eingereihten Jobs auf höchstens zwei je Worker; ein resumierbarer 8-Partien-Lauf mit 8 Workern schloss alle Partien in 1,0 s ab. Der vollständige Windows-CTest-Lauf nach dem Driver-Fix bestand 7/7 in 128,60 s.

Der erste Worker-Pilot scheiterte außerdem am fehlenden LLVM-MinGW-Runtime-Verzeichnis in der Prozess-`PATH` (Engine-Exitcode `0xC0000135`, DLL-Ladevorgang fehlgeschlagen). Der Pilot wurde mit `work/llvm-mingw-20261202-ucrt-x86_64/bin` an `PATH` wiederholt und bestand. Für den Hauptlauf wird dieser Runtime-Pfad explizit gesetzt und im N2-Laufprotokoll notiert. Das N2-Datenmanifest bleibt gleich; die ersten acht deterministischen Spiele aus Seed 4242002 werden bei der Fortsetzung übersprungen.


