# Vorbereitungs- und Startcheckliste — Operation 3600 V5.1

**Status bei Erstellung: NICHT FREIGEGEBEN.** GitHub-Abfrage 28.12.2026: Die offene lokale Abnahme ist noch nicht belegt. PR #61–63 sind Entwürfe. Kein Commits- oder PR-Status ersetzt einen realen lokalen Test. Keine neue Forschung starten, bevor der Owner alle Gates abgenommen hat.

Quelle der verbindlichen Reihenfolge: https://github.com/Cola968/blackthink/issues/57#issuecomment-8126797719
Referenzbestätigung: https://github.com/Cola968/blackthink/issues/57#issuecomment-8127178319

## P0 — Sicherung und PR-Check

- [ ] Lokalen tatsächlichen HEAD, Worktree-Status und lokale Artefaktpfade erfassen. Historischer Audit-Bezug: 39f631be163c849088ffe4aa9b77fdf59b7fd0fe. Nicht blind auf diesen Commit zurücksetzen.
- [ ] Mirror AVG3 float-Kopie: SHA256 6848393f71e8fb7eb8db2d39cce7796a29751ea42fa979f5eff3a4535bd03e1f.
- [ ] Mirror AVG3 BNN-Kopie: SHA256 49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22.
- [ ] MAX-A2: echte zugehörige lokale Source-/Binary-/Netz- und UCI-Konfigurationsbelege erfassen; keine Ersatzwerte. Kopien außerhalb veränderlicher Arbeitsdateien ablegen. Originale und Sicherungen per SHA256 abgleichen. Referenzen einfrieren.
- [ ] PR #61: EvalFile-Fehler, falsches/fehlendes Netz, EOF/Timeout müssen zuverlässig zum Abbruch führen. Echter Netz- und Binary-Hash unabhängig vom Load-Text; Fixed-Node-Parität einschließlich Depth, Nodes, Score und Bestmove. https://github.com/Cola968/blackthink/pull/61
- [ ] PR #62: methodische Prüfung; synthetische Tests allein belegen keine echte Holdout- oder K1-Freigabe. Prüfkonfiguration an tatsächliche Binär-, Netz-, Gegner-, Eröffnungs- und PGN-Belege binden. https://github.com/Cola968/blackthink/pull/62
- [ ] PR #63: ursprünglichen vollständigen NNUE-Test erfolgreich abschließen; Timeout ist BLOCKED/FAIL, begrenzte Coverage kein Ersatz. Rochade, En passant, Umwandlung, King-Bucket-Wechsel, Make/Unmake, Nullmove und Refresh abdecken. Für SIMD-Behauptung tatsächliche AVX2-/SIMD-Aktivität belegen. https://github.com/Cola968/blackthink/pull/63
- [ ] Vollständige Rohlogs, Pfade, Prüfsummen und Owner-Abnahme sichern.

## Schritte 1–4 (strikt seriell, jeweils Owner-Abnahme)

1. **Codex — Bug-Audit.** Tatsächlichen HEAD verifizieren. HistPrune fehlende Schach-/Matt-Ausnahme, übrige vier Suchbefunde und Teacher-Korrektheit gegen echte Quellen und Tests abhaken. Rohlogs. Kein Überspringen.
2. **Claude — Holdout.** Alle relevanten Cloud-Kandidaten lokal gegen den versiegelten 600er-Holdout und exclude-keys.hex abgleichen. Keine Holdout-Rohpositionen auf GitHub, keine Kontamination.
3. **Codex — Lazy Accumulator.** Fertigstellen, bitgenaue Parität, identische Fixed-Node-Ergebnisse und gepaarte reproduzierbare Zen-3-NPS-Messungen. Reine Performanceänderung darf keine Suchresultatabweichung verstecken.
4. **Claude — H768/H512.** Fair auf AVG3 mit 100-W-GPU-Limit und vorab festgelegtem realistischen SPRT-/Zeitbudget vergleichen. H768 muss nicht gewinnen: Gate PASS bedeutet eine methodisch gültige abgehandelte Entscheidung, einschließlich dokumentierter Beibehaltung von H512 bei keinem klaren Nutzen.

Jede Stufe: PASS / FAIL / BLOCKED / NOT RUN, Rohlogpfad, Commit, Artefakt-Hashes, Owner-Abnahme einschließlich Zeitpunkt. Nicht eigenmächtig überspringen oder aufgrund der geplanten Startzeit abkürzen.

## Betriebsbereitschaft

Vor dem unbeaufsichtigten Einsatz der Kampagne prüfen:
- [ ] Lokaler Benchmark-/Selfplay-/Trainingsablauf verfügbar und Referenz lädt ohne Fallback. Speicher aller verwendeten Laufwerke gemessen. Keine unnötigen Datenkopien.
- [ ] RTX 4070 tatsächlich auf 100 W begrenzt; Telemetrie und Temperaturwache funktionieren.
- [ ] Leiser Nachtbetrieb geprüft: maximal vier Worker, gern zwei; Nutzer bestätigt Geräuschniveau. Bis zur Bestätigung keine unbeaufsichtigte rechenintensive Nachtlast.
- [ ] Existierender Supervisor kann bereits autorisierte Jobs unabhängig von Claude betreiben; Profilwechsel 22:00/09:20, Abbruchdeadline 29.12. 22:00 CET, Checkpoints, begrenzte Wiederholungen und Schutzregeln überprüfbar. Falls nicht bereit, innerhalb der Freigaben absichern, sonst unsichere Jobs pausieren.
- [ ] Claude Code mit Opus 5.6 (falls verfügbar), Medium, keine Zusatznutzung aktiviert, verbleibende Session-/Wochenlimits lokal geprüft. Keine zweite KI-Sitzung während der Kampagne.
- [ ] Kampagnenbranch aus dem tatsächlich abgenommenen lokalen Stand, nicht aus diesem Dokumentationsbranch. Original-Baseline und Arbeitsstand getrennt. Beste bestätigte Referenz als initiales final gesichert.
- [ ] START erst nach allen Abnahmen und ausdrücklichem Startsignal; bei Verzögerung Deadline nicht verschieben.

## Übergabe der Dokumente an den lokalen Rechner

Dieser Branch enthält nur Vorbereitungstexte. Er ist auf dem historischen Audit-Commit angelegt; Engine-Code daraus nicht als Kampagnenstand übernehmen. Kein Checkout oder Merge erforderlich.

Im bestehenden lokalen Blackthink-Repository, wenn der Owner das Abrufen erlaubt, mit PowerShell:
```powershell
$prep = 'codex/operation-3600-marathon-prep-20261228'
git fetch origin $prep
if ($LASTEXITCODE -ne 0) { throw 'Abruf des Dokumentationsbranches fehlgeschlagen' }
$dir = Join-Path (Get-Location) 'marathon-prep-v51'
if (Test-Path $dir) { throw 'Zielordner besteht bereits. Vorhandene Dateien prüfen; nichts überschreiben.' }
New-Item -ItemType Directory -Path $dir | Out-Null
foreach ($name in @('MARATHON.md', 'PRESTART.md', 'STATE.template.md')) {
    $lines = git show "FETCH_HEAD:docs/operation-3600/$name"
    if ($LASTEXITCODE -ne 0) { throw "Abruf von $name fehlgeschlagen" }
    $lines | Set-Content -LiteralPath (Join-Path $dir $name) -Encoding utf8
}
```
Damit werden nur die drei Dokumente in einen neuen lokalen Ordner geschrieben. HEAD, Engine-Code und Champion bleiben unverändert. Kein ungeprüftes Überschreiben bereits laufender Dokumente/Zustandsdateien.

## START — genau dann senden, wenn die Vorbereitung akzeptiert ist

> Lies marathon-prep-v51/MARATHON.md und marathon-prep-v51/PRESTART.md vollständig. P0 sowie die vier vereinbarten Schritte sind nachweisbar abgenommen. Hiermit erteile ich die Startfreigabe für Operation 3600 V5.1. Du bist ab jetzt der einzige KI-Entwickler. Prüfe die tatsächliche Referenz, speichere Start und feste Deadline (29.12.2026, 22:00 CET) dauerhaft und beginne autonom. Nutze STATE.template.md als Vorlage, ohne einen vorhandenen Kampagnenzustand zu überschreiben. Halte den Nachtbetrieb und das Null-Euro-Budget ein. Warte nicht auf weitere technische Forschungsentscheidungen von mir.

## RESUME — bei Kontextverlust oder Rückkehr nach Nutzungslimit

> Setze die laufende Operation 3600 V5.1 fort. Lies marathon-prep-v51/MARATHON.md und die aktuelle MARATHON_STATE.md. Prüfe die unveränderte Deadline, den aktuellen Zeitstand, die tatsächlichen Prozesszustände, Checkpoints und inzwischen entstandenen Ergebnisse. Vermeide doppelte Jobs. Arbeite an der sinnvollsten bereits autorisierten Aufgabe weiter, solange die Deadline und Schutzbedingungen es zulassen. Starte keine neue Kampagne. Wenn die Deadline verstrichen ist, beende verbleibende Kampagnenjobs sicher und werte nur rechtzeitig entstandene Ergebnisse aus.

## Hinweis

Die erwartete Maximallaufzeit von 32 h 30 min setzt einen freigegebenen Start am 28.12. um 13:30 voraus. Vorbereitungsaufgaben und reale Abnahmen sind nicht durch diesen Dokumentationsbranch erledigt. Ein späterer Start verkürzt die Kampagne.
