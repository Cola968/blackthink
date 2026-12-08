# Blackthink V0.5 N2 — unabhängiger Trainings- und Spielstärkebericht

Stand: 2026-12-08. Ergebnisse lokal auf Windows/Ryzen 7 5700X/RTX 4070 erhoben. Die Build-Arbeitskopie `work/blackthink-v05-build-snapshot` enthält keine `.git`-Metadaten; für diesen Snapshot wird kein lokaler Branch oder Commit behauptet. `main` und Claude-Branches wurden nicht verändert. Der ausführliche Bericht, alle Rohdaten und Laufartefakte liegen unter `outputs/n2-2026-12-08/`.

## Ergebnis in Kürze

- N2 wurde mit dem Codex-QAT-N1-Checkpoint (H=128) warmgestartet und auf **1.016.047 gefilterten Positionen** trainiert.
- Das Daten-Gate D1–D5 bestand. Das Skalierungs-Gate war bereits auf dem Codex-QAT-N1-Datensatz unabhängig bestanden; N1-Q1–Q3 ebenfalls. Claudes separater N1-Bericht mit dessen D5/Q3/Skalierungsfehlern bleibt unverändert und ist nicht mit der hier verwendeten Codex-QAT-Basis zu verwechseln.
- N2-Training: 40 Epochen, 2.200 Schritte, 58,5 s; bestes Validierungs-Loss 0,00178183 bei Epoche 37/Schritt 2035.
- Der exportierte N2-Netzstand bestand Q1–Q3. SHA-256: `9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22`.
- N2 erzielte in allen drei festen Zeitmodi positive Punktschätzungen gegen das lokal reproduzierte SEEQ-Binary. Die 3+0,03-Messung blieb beim vorregistrierten SPRT unentschieden. Die Tests sind **relative Vergleiche gegen dieses SEEQ-Binary**, keine CCRL-Kalibrierung und keine offizielle CCRL-Einstufung.

## Datenbasis und unabhängige Gates

Self-Play-Erzeuger und Generator-Konfiguration:

- Engine-Quellcommit: `8b3ed66a83bcc50960bb40589b2a62865c8a02c1` (SEEQ-Basis); Engine-Binary SHA-256 `6d6aadb3f891471f73dcc307e6b461f17f1e87a4812b03ca2d669c30c0767633`.
- Generator-SHA-256: `c506bb6652fa0b3f22ed2b2eca69f3d239e7ff5dff2b41dd49629b156a970cc0`.
- Seed 4242002; 2.000 Suchknoten; Hash 16 MiB; 8 zufällige Halbzüge; Sampling alle 3 Halbzüge; maximal 300 Halbzüge; acht Worker mit begrenzter Warteschlange und resumierbarer, indexierter Ausgabe.
- Insgesamt 45.000 Rohpartien (darunter 18 unvollständige Partien ohne verwertbare Labels), 1.648.363 gesammelte Suchpositionen, 375.262.992 Bytes. Der Hauptlauf verarbeitete 44.992 noch offene Jobs in 4.444,3 s (607,4 Partien/min); der deterministische 8-Partien-Smoke war vorab abgeschlossen. Pro Rohdatei ist SHA-256 in `raw-game-sha256.jsonl` festgehalten; Manifest-SHA-256 `6dfd3a7ed1ef24f625f3fb3d2129a0f2068b102418c428b9a8892d4c8fb214d5`.
- Filtern: |Score| ≤1.000 cp, keine Check-Stellungen, keine taktische beste Antwort, keine Matt- oder fehlenden Scores, keine unvollständigen Partien; positionenweite Deduplizierung; Ausschluss der 3.179 N1-/N2-Evaluations-Eröffnungspositionen (Ausschlussdatei SHA-256 `83840889c6a5e5fbed6d324c5ac2b1019f07ee1848038dfb2ca9cca4787a6a1a`).

Gefilterte Ausschlusszahlen: Check 168.069, Dubletten 7.285, Score außerhalb des Limits 94.656, Matt 36.136, fehlender Score 33, taktische beste Antwort 324.373, unvollständig 1.764. Ergebnis: 1.016.047 Positionen, davon 913.178 Train und 102.869 Validation. Dataset- und Pack-Prüfungen haben Prüfsummen, Spiele, Shards, Aufteilung und Positionen unabhängig erneut verifiziert.

| Gate | Ergebnis | Unabhängig beobachtet |
|---|---|---|
| D1 Dataset/Pack-Integrität | PASS | 1.016.047 JSONL- und BTDATA-Zeilen stimmen überein |
| D2 Eröffnungsleckage | PASS | 0 Überschneidungen mit 3.179 evaluierten Stellungen |
| D3 Score-/Ergebnisrichtung | PASS | 21 Score-Bins, Spearman 0,967532; 0 unbekannte WDL |
| D4 Materialabdeckung | PASS | alle acht Trainings-Buckets ≥47.557 Zeilen (Grenze 500) |
| D5 Duplikate/Train-Valid-Leckage | PASS | 0 Duplikate |

Die vorherige Skalierungskurve auf Codex-QAT-N1-Daten ergab 25/50/100 % = 38.021/76.531/152.539 Train-Positionen und Validierungs-Loss 0,00303248/0,00244648/0,00219318. Verbesserung von 50 auf 100 %: 10,35 % (Gate ≥5 % bestanden). Q1–Q3 für das N1-QAT-Warmstartnetz bestanden; der ursprüngliche Claude-N1-Bericht wies separat Fehler aus und wurde weder verändert noch als bestanden ausgegeben.

## Training, Hardware und Quantisierung

- RTX 4070 12 GB; PyTorch 2.15.0+cu132, CUDA Runtime 13.2. Vor dem Lauf: 1.460 MiB Anzeige-/Desktopbelegung, 0 % GPU und keine Compute-Prozesse. Während des einzigen Trainingsprozesses: beobachteter Status 2.409 MiB und 59 % GPU; kein zweiter GPU-Lauf. Nach Abschluss wieder 1.460 MiB und 0 %.
- BT-A1 H=128, QAT, Batch 16.384, 40 Epochen, AdamW, LR 0,0001, LR-Endverhältnis 1 %, WD 0,1, WDL-Lambda 0, Seed 2, deterministische CUDA-Algorithmen, 8 CPU-Threads. Es wurden nur Modellgewichte aus dem Codex-QAT-Checkpoint geladen; Optimierer und Scheduler starteten neu.
- Startcheckpoint SHA-256 `4262b9589b59b803dca08504c37f905b822f8d097b4e62b15f9139514bf21c3a`. Best-Checkpoint `train-n2-qat/best_checkpoint.pt` wurde für den Export verwendet; finaler Trainingscheckpoint blieb separat erhalten.
- Laufzeit 58,5 s, 2.200 Schritte. Bestes Val-Loss 0,0017818287353 (Epoche 37/Schritt 2035); Abschluss-Epoche 40 Loss 0,0017843054288.
- Q1 Engine lädt das exportierte BTNN. Q2 Python/Engine-Integervergleich: 0/6 Abweichungen. Q3 auf 100.000 Validierungspositionen: Mean 0,499328 cp, P99 0,990180 cp, Maximum 1,000085 cp (Grenzen 5/60 cp). Q1–Q3 PASS.
- Exportiertes Netz: `n2-v0.5-h128-qat.bnn`, SHA-256 `9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22`; internes BTNN-Checksum `5cfb0c4105c103ae4a74ed2523e888a1d5b1da069acab308c9d3e74054c1fda9`.

## Unabhängiger Vergleich gegen SEEQ

Kandidat: unverändertes Windows-Release-Binary SHA-256 `8d4bf738d1f8bdb8d64c548755b98fb14cd3837672e98d9b600f39316a9236fc` mit N2-`EvalFile`. UCI-ID des Binaries: `Blackthink 0.4`; es besitzt kein `Threads`-UCI-Feld und sucht standardmäßig mit einem Thread. Referenz: lokal regeneriertes SEEQ aus Commit `8b3ed66a83bcc50960bb40589b2a62865c8a02c1`, SHA-256 `6d6aadb3f891471f73dcc307e6b461f17f1e87a4812b03ca2d669c30c0767633`. Beide Engines: Hash 128 MiB, Ponder-Standard `false`; `python-chess` verwaltet `Ponder` und lehnt dessen manuelle Konfiguration ab, daher wurde die falsche Option nicht übergeben. Eröffnungen: 100 verschiedene, farbvertauschte Paare pro Zeitmodus aus den ersten 100 Zeilen von `balanced_8ply_confirm_exact.txt` (SHA-256 `49149042d7f06dabc386b83a3ab148b924fc15b8b438a123b433e2341bb73ca8`). Drei parallele Paare, feste Paarzahl ohne SPRT-Frühstopp. PGN, JSONL-States und Logs wurden unabhängig gegeneinander geprüft; 0 Forfeits.

Die Elo-KI werden aus den 100 gepaarten Eröffnungsergebnissen pentanomial berechnet (95-%-Normalintervall auf Basis der Varianz gepaarter Punkte). SPRT testete H0=0 gegen H1=+20 Elo, α=β=0,05, frühestens ab 30 Paaren. Es werden keine Modus-Ergebnisse gepoolt, da dieselben Eröffnungen zwischen Zeitmodi wiederverwendet wurden.

| Bedenkzeit | Partien / Paare | W/D/L N2 | Relative Elo (95-%-KI) | SPRT / LLR | Laufzeit | Forfeits |
|---|---:|---:|---:|---|---:|---:|
| 1+0,01 | 200 / 100 | 92/58/50 | +74,1 [+34,5; +115,6] | H1 akzeptiert bei Paar 83, LLR +3,01; final +3,25 | 180 s | 0 |
| 3+0,03 | 200 / 100 | 80/70/50 | +52,5 [+15,3; +91,0] | inconclusive, final LLR +2,38 | 560 s | 0 |
| 10+0,1 | 200 / 100 | 93/70/37 | +100,0 [+60,2; +142,5] | H1 akzeptiert bei Paar 45, LLR +2,96; final +4,71 | 1.904 s | 0 |

Die Messungen sind eine erste Kurzzeit-/Festpaar-Baseline. Keine CCRL-Kalibrierung, keine offizielle CCRL-Elo und kein Vergleich mit Claudes ursprünglichem SEEQ-Binary (das lokal nicht vorhanden war). Die Punktschätzungen liegen in allen Modi über SEEQ; der formale vorregistrierte SPRT ist bei 1+0,01 und 10+0,1 positiv, bei 3+0,03 unentschieden. Weitere Eröffnungen und Partien wären nötig, um Stärke außerhalb dieser 100 Paare präziser zu generalisieren.

## Ausführungsabweichungen und Nachprüfbarkeit

1. Ein erster GPU-Aufruf verwendete fälschlich das nicht vorhandene Unterkommando `train` und wurde mit Exitcode 2 abgewiesen; dadurch startete kein Trainingsprozess. Der korrigierte direkte CLI-Aufruf lief exakt einmal auf CUDA.
2. Ein erster Match-Smoke versuchte `Ponder=false` über `python-chess` zu setzen und wurde vor dem ersten Zug abgewiesen. Beide Engine-Defaults wurden anschließend unabhängig abgefragt und waren `false`; der korrigierte Smoke spielte ein Farbwechselpaar regulär. Dieser Smoke ist in keiner der drei Hauptkampagnen enthalten.
3. Der korrigierte Smoke endete 1/1/0 aus N2-Sicht bei nur zwei Partien und hat kein interpretierbares Elo-KI; er ist nicht in die Hauptmessungen eingerechnet.
4. Weder Self-Play-Rohpartien noch Checkpoints oder Netz wurden auf GitHub veröffentlicht. Die vollständigen lokalen Artefakte sind anhand der beiliegenden SHA-256-Manifeste nachprüfbar.

## Artefakte

Alle Dateien liegen unter `outputs/n2-2026-12-08/`: `N2-PLAN.md`, Rohpartien `selfplay-seed4242002/`, `raw-game-sha256.jsonl`, Dataset `dataset-filtered/`, Pack `dataset-packed/`, D1–D5-Audit `data-qc.json`, Training `train-n2-qat/` plus `train-n2.log`, Netz `n2-v0.5-h128-qat.bnn`, Exportreport `n2-export-report.json`, drei vollständige Paired-PGN/State/Log-Sätze, `postrun-audit.json` und `artifact-checksums.sha256`.

Korrektur zum ursprünglichen Bericht: Der dort genannte Manifest-Hash war veraltet. Der SHA-256 des beigefügten `artifact-checksums.sha256` ist `c75015326c88ba286c656bfee615a4c185e4d91f817a9384f541c1c553f749e4`; er stimmt mit `artifact-checksums.sha256.sha256` überein. Das Prüfsummenmanifest enthält 45.078 Einträge: die N2-Ergebnisse und die 13 für Reproduktion benötigten N1-/Quell-/Engine-Eingaben. Der Bericht selbst und die beiden Manifestdateien werden nicht in dieses Manifest aufgenommen, um Selbstreferenzen zu vermeiden.

