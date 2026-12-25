# AVG3 Rückkehrpaket – nur privat / Research only

**Jetzt nicht auf dem PC ausführen.** Keine Originalgewichte in der Cloud gefunden. Diese Ergänzung des bestehenden HOME RETURN enthält ausschließlich Code/Manifest. Sie ersetzt nicht die bisherige MAX-A2-Verifikation, keine Main-/Champion-/Bot-Änderung. Keine Uploads, Löschungen, GPU- oder Trainingsstarts. Windows-Laufzeit hier nicht getestet.

## Belegte Provenienz

Original-Handover: [A3-H512-HANDOVER-2026-12-22.md](https://github.com/Cola968/blackthink/blob/claude/analysis-calib-mirror-20261222/docs/V0.7/A3-H512-HANDOVER-2026-12-22.md), Git blob f0366ec3eb9d325d673c81872007c5981d0b882d (auch exakt gleich in codex/n7-dna-holdout-summary-20261222). Erwartete Original-SHAs im Manifest: AVG3 BNN, AVG3 PT, E18/E19/E20, config, Warmstart A13C0, neun Pack-Manifeste. Originalpack **pack-auto-14-train-p4**, nicht pack-auto-16. Das tatsächliche config.json nennt Seed6, BT-A3 H512 / bucket1, Batch16384, QAT, 20 Epochen, LR2e-4→2e-5, WDL-Lambda0, WeightDecay0, chunk-v1 262144, Torch2.15.0+cu132, NumPy2.5.3. Historischer Kommentar im averaging-Script sagt seed2; entscheidend sind tatsächliches config/hash und Handover. Dessen tatsächlicher Code mittelt E18–20 *eines* Laufs und speichert Modell/step/config/averaged_epochs, **keinen Optimizer/RNG**. AVG3.pt erlaubt allenfalls kontrollierten Modellwarmstart mit neuem Optimizer. Auch ein BNN ist kein Float- oder Optimizer-Checkpoint. Exaktes Resume BLOCK, bis die dazu passende vollständige checkpoint.pt-Identität, Scheduler/Optimizer/RNG/Step und Pack separat belegt sind. Keine Ableitung von Modellgewichten aus Hashes.

## Bei Rückkehr (PowerShell, Python ≥3.11)

1. PC nach Max' Rückkehr bereit, separaten Research-Worktree mit unverändertem HOME RETURN öffnen. Keine Automatismen. Aus Repo-Root zuerst read-only Intake (auch tatsächliche SHA jedes Shards im Originalpack, kann dauern; keine Kopie):
   ```powershell
   .\research\home-return-20261225\avg3-return\AVG3-RETURN.ps1 -Gen2RunRoot 'D:\Blackthink\gen2-run'
   ```
   Angegebene Wurzel ist die **gen2-run**-Ebene; tatsächlichen Pfad selbst eintragen. Erwartete Dateien müssen exakt an den relativen Pfaden vorliegen. Falsche/fehlende Dateien werden NICHT ersetzt. BNN-ready ist von Modell-Export-ready und Optimizer-Resume getrennt. Checkpoint.pt ohne vertrauenswürdigen Originalhash bleibt ungeprüft; bitte als separaten vollständigen Sicherheitsstand manuell identifizieren, nicht aus diesem Tool löschen/reparieren.
2. Expliziter lokaler Backup-Schritt: neuer Ordner außerhalb Originalwurzel, möglichst zweites physisches Laufwerk (nie bestehende Datei überschreiben). Kopiert nur SHA-exakte Dateien, re-hasht Quelle und Ziel; alle passenden Pack-Manifeste, Shards nur mit expliziter Option. Für vollständigen Originalpack:
   ```powershell
   .\research\home-return-20261225\avg3-return\AVG3-RETURN.ps1 -Gen2RunRoot 'D:\Blackthink\gen2-run' -Mode Backup -OutputDir 'E:\Backup\Blackthink-AVG3-20261226' -IncludeOriginalPack -Execute
   ```
   Benötigt genügend freien Platz (alle gewählten Dateien +64MiB). Ohne -IncludeOriginalPack werden nur exakte Modelle/Manifeste, nicht Pack-Shards gesichert. Fehler -> Teilordner bleibt als Quarantäne; niemals löschen/überschreiben, neuer Ordner nach Prüfung. Zweiter physischer Standort nicht automatisch verifiziert; keine Freigabe zur Löschung. 
3. Technischer Test: SHA-exakter lokaler AVG3-BNN + gepinntes MAX-A2 (39f631be…, vorhandener HOME-RETURN Windows-Build). Engine-Binary SHA aus verifizierter eigener Build-Quittung eintragen, nicht raten. Vorliegende HOME RETURN UCI-Smoke-Version wird per Git-Blob geprüft:
   ```powershell
   .\research\home-return-20261225\avg3-return\AVG3-RETURN.ps1 -Gen2RunRoot 'D:\Blackthink\gen2-run' -Mode Smoke -Engine 'D:\Research\blackthink.exe' -EngineSHA256 '<exakter eigener Build-SHA256>' -Execute
   ```
   Das Tool übernimmt nur technischen NNUE/5k startpos Legalitäts-Smoke. Kein Elo-Befund.
4. Nur nach Backup, bei explizitem Bedarf optional AVG3-Neuexport als **separate Quarantäne**, Original-AVG3.pt+config und vollständiger echter Originalpack müssen SHA-exakt sein. Separater Worktree des historischen Handover-Refs mit genau gepinnten Trainer-/Exporter-/Hilfsdateien (Git blobs in Manifest; Windows CRLF-Konvertierung auf diese Dateien vermeiden, nicht global ändern). Bestehendes Python mit historischen Abhängigkeiten, keine automatische Installation; UCI-Engine wie oben. Export verwendet ursprünglichen --fast-validation und zwingt Engine-Crosscheck; resultierende SHA muss dem Original entsprechen. Abweichung bleibt BLOCK, Output nicht als AVG3 verwenden.
   ```powershell
   .\research\home-return-20261225\avg3-return\AVG3-RETURN.ps1 -Gen2RunRoot 'E:\Backup\Blackthink-AVG3-20261226' -Mode Export -OutputDir 'D:\Research\avg3-reexport-20261226' -ResearchSourceRepo 'D:\Research\mirror-original-worktree' -Engine 'D:\Research\blackthink.exe' -EngineSHA256 '<exakter eigener Build-SHA256>' -Execute
   ```
   Kein automatisches Rekonstruieren von avg3.pt, wenn PT fehlt. E18–20-SHAs werden trotzdem separat inventarisiert; Rekonstruktion aus exakten Epochen wäre erst eigene forensische Untersuchung, ggf. abweichender Serializer. Weder Modell-/Tensor-Ähnlichkeit noch erneute BNN-Datei ohne Ziel-SHA beweist Original.
5. Tests der tatsächlichen Spielstärke separat: erst Original-AVG3 vs Gen13 auf **identischem** MAX-A2-Binary (Hash 64, Threads 1, gleicher Optionssatz wie HOME RETURN); feste neue gepaarte Eröffnungen mit Farbtausch, vollständige historische und geschützte Holdout-Ausschlüsse, 128 Paare fixed-node 25k als Screen, dann unabhängige 512 Paare 10+0.1 wenn sinnvoll, unveränderte Tests ohne Zwischenstopp, CI/Pentanomial/Zensuren/Timeouts berichten. Vor Start tatsächlichen PGN-/Eröffnungshash und Run-ID festschreiben, spezielle lokale verfügbare Ressourcen/Max Hardwaregrenzen einhalten. Neue Kandidaten erst einzeln gegen AVG3 mit gleichen Optionen testen; Kombination separat. Kein additives Elo, keine automatische Beförderung. Claude NodeTM und LmrCutoffCnt laufende Bestätigung nicht duplizieren oder abbrechen.

## Daten- und Releasegrenzen

Alle neun historischen Pack-Manifeste werden inventarisiert, aber nur der Originalpack wird vollständig nach Shard/Zeilen-Byte-Größe/SHA geprüft. Diese Prüfung beweist Herkunft, keine neue Train/Dev/Test-Freigabe. V3 oder neu gelabelte eigene Daten in separaten, unauswechselbaren Pack-Verzeichnissen, vollständige Partiepfade und Ausschlussnachweise, dedup train/dev/test getrennt. Kein E045/E077-Reuse ohne unabhängigen Freigabebeleg. Kein Train-Skript startet automatisch. GPU-Hardware-Regeln (100W, Pause80°C, Abbruch83°C und bestehende Schutz-/Lease-Mechanik) unangetastet.

## Technische Verifikation hier

Python synthetisch 7 Tests: exact intake/wrong BNN/wrong shard/local backup+no-overwrite/inside-root reject/path escape/symlink. Keine Projektweights, kein Training, kein UCI-/Windows-Run auf AVG3; keine Windows PowerShell verfügbar in dieser Umgebung. Der tatsächliche Test und die exakten lokalen Originale stehen aus.
