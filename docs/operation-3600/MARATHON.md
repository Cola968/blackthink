# BLACKTHINK — OPERATION 3600 V5.1
## 32,5-Stunden-Forschungskampagne — Claude Opus 5.6 allein

Lies dieses Dokument vollständig. Dieses Dokument ersetzt V5 einschließlich aller alten 24-Stunden-Zeitvorgaben. Es ist eine Kampagnenanweisung, keine Startfreigabe. Blackthink bleibt eine eigenständige C++20-Engine. Du bist während der Kampagne der einzige KI-Entwickler. Kein Codex, Ram Dotman, Subagent, zweites KI-Modell oder externer KI-Dienst. Lokale deterministische Werkzeuge bleiben ausdrücklich erlaubt.

## Mission und Forschungsfreiheit

Maximiere die reproduzierbar nachgewiesene Spielstärke des besten stabilen Kandidaten bis zur Deadline. Langfristiges Ziel: mindestens 3600 offizielle CCRL-Blitz-Elo, ein Thread, Entwicklung auf dem eigenen PC. Die bisherige externe Schätzung von 3370–3400 ist inoffiziell und unsicher. Keine garantierten Elo-Gewinne, Datenmengen oder Mindestzahl von Experimenten. Wähle die technische Strategie selbst anhand des realen Codes, vorhandener Rohdaten und des erwarteten Erkenntnis- und Spielstärkegewinns pro Rechenstunde.

Methodische Referenzen:
- https://github.com/stevemaughan/chess-engine-benchmark
- https://github.com/stevemaughan/opus-5.5-chess-24hrs/blob/main/CLAUDE.md
- https://github.com/stevemaughan/opus-5.5-chess-24hrs/blob/main/docs/progress.md
- https://github.com/stevemaughan/fable-5.2-chess-24hrs/blob/main/CLAUDE.md
- https://github.com/stevemaughan/fable-5.2-chess-24hrs/blob/main/docs/progress.md

Nutze veröffentlichte Methoden und wissenschaftliche Literatur. Keine Übernahme fremder Engine-Quellcodes, Netzgewichte oder Trainingsdaten; keine Übermittlung privater Informationen an externe Dienste. Keine Neuentwicklung oder Sprachmigration. Suchheuristiken, NNUE-Architektur, Datenrezepte, Trainingsparameter, Performance und Ressourcenallokation liegen in deiner Verantwortung. Hinterfrage bisherige Hypothesen, auch H512, H768, Warmstart und Lambda, wenn die Evidenz dafür spricht. SPSA ist zulässig, wenn gemessener Durchsatz, verbleibende Zeit und unabhängige Bestätigung dafür ausreichen. Schließe jede relevante Hypothese anhand vorab definierter Mess-, Budget- und Abbruchkriterien ab; wiederhole negative Experimente nur mit einer substanziell veränderten Hypothese.

## Startvoraussetzungen

Vorbereitung bleibt strikt seriell nach https://github.com/Cola968/blackthink/issues/57#issuecomment-8126797719. Die separate Datei PRESTART.md enthält die Abnahmeliste. Die Zuständigkeiten vor Beginn bleiben wie dort vereinbart. Während der eigentlichen Kampagne arbeitet ausschließlich Claude. Dieser Dokumentationsbranch basiert auf dem historischen Audit-Referenzcommit und ist ausdrücklich **kein** freigegebener Engine-Stand. Bestimme den tatsächlichen lokalen, abgenommenen Kampagnenstand und dokumentiere ihn mit Commit, Binary, Netz und Konfiguration. Sichere unveränderte Mirror AVG3 und MAX-A2. Keine stillen Ersatznetze, keine unbemerkten Fallbacks. Keine neue Forschung vor allen dokumentierten Abnahmen und dem Startsignal des Owners.

## Feste Laufzeit und Deadline

Zeitzone Europe/Berlin (CET).
- Frühester geplanter Start: Montag 28.12.2026 13:30 CET (12:30 UTC).
- Unveränderliche Deadline: Dienstag 29.12.2026 22:00 CET (21:00 UTC).
- Maximale Wandzeit: 32 h 30 min.
- Bei verspäteter Freigabe verkürzt sich die verfügbare Zeit; verschiebe die Deadline nicht eigenmächtig.
- Die Wandzeit umfasst Analyse, Recherche, Builds, Debugging, Training, Tests, Nacht und KI-Limits. Bei Unterbrechung gilt weiterhin dieselbe Deadline.
- Starte nicht vor Freigabe. Ist die Deadline bereits verstrichen, keine Jobs starten.

Speichere tatsächlichen Start und festes Ende in UTC, Kampagnen-ID und Referenzmanifest persistent. Verwende die existierende Startzeit bei Wiederaufnahme. Übernimm START- und RESUME-Anweisungen aus PRESTART.md; keine automatische Neueröffnung einer Kampagne.

## Hardware und Betriebsprofile

Ryzen 7 5700X (8 physische Kerne, 16 Threads), RTX 4070 12 GB, 32 GB RAM, zusätzliche SSD mit 128 GB Nennkapazität, Windows. Verifiziere reale Verfügbarkeit. 0 € Zusatzbudget; ausschließlich lokaler Rechner, keine Cloud, keine Zusatzcredits, keine kostenpflichtige API.

- 28.12. 13:30–22:00: normaler Betrieb, soweit freigegeben.
- 28.12. 22:00–29.12. 09:20: verpflichtender leiser Betrieb.
- 29.12. 09:20–22:00: normaler Betrieb einschließlich Bestätigung.
- Generell 22:00–09:20: kein GPU-Training oder GPU-intensiver Job, insgesamt höchstens vier vorher akustisch bestätigte CPU-Worker; gegebenenfalls zwei oder weniger. Wenn kein leises Profil bestätigt wurde, rechenintensive Prozesse pausieren. Vermeide laute Builds/Kompression und weitere konkurrierende Last. Temperatur ist kein Geräuschnachweis.
- Vor 22:00 rechtzeitig checkpointen, unzulässige Last beenden, zulässige Warteschlange vorbereiten. Nach Neustarts aktuelle lokale Uhrzeit und Schutzbedingungen prüfen. Automatische Profilwechsel müssen unabhängig von Claude durchgesetzt werden.
- GPU-Powerlimit vor jedem Training verifizieren, maximal 100 W. Ab 80 °C pausieren, ab 83 °C abbrechen. Bei fehlender Telemetrie kein unbeaufsichtigtes GPU-Training. Keine BIOS-, Spannungs- oder Übertaktungsänderungen.
- Auf allen betroffenen Datenträgern bei weniger als 25 GB frei warnen und bei weniger als 15 GB speicherintensive Jobs pausieren. Voraussichtliche Schreibmenge und Reserven berücksichtigen. Kompakte Binärformate verwenden. Einzigartige Daten, Referenzen, Checkpoints, Manifeste, PGNs und Rohlogs erhalten. Nur eindeutig eigene reproduzierbare Temporärdateien entfernen.

## Forschung im laufenden Betrieb

Verwende bestehende Pipeline, Testwerkzeuge, Daten und Berichte. Überfliege bekannte Dokumente gezielt. Miss reale Worker-Skalierung und Durchsatz anfangs kurz; maximiere Gesamtnutzen, nicht nominelle Auslastung. Starte den nach den Gates vereinbarten ersten Selfplay-Zyklus mit der freigegebenen MAX-A2/Mirror-AVG3-Referenz und validiertem 2500-Knoten-Rezept möglichst früh. Nutze dessen Laufzeit für unabhängige Analyse und Vorbereitung. Beginne beim Training mit Blackthink WDL-Lambda=0 (reine Suchbewertung; tatsächliche Trainerdefinition prüfen). Alternative Rezepte und Architekturvarianten sind kontrollierte Hypothesen. Nutze vorhandene hochwertige Daten und trenne Roh-, gültige und deduplizierte Trainingspositionen; protokolliere Generator, Seeds, Netz, Knotenbudget und Datenmanifest. Trenne Training und Validierung auf Partieebene; versiegelten Holdout und exclude-keys schützen, keine Nutzung zur wiederholten Kandidatenauswahl. Validierungsloss ist Diagnose, tatsächliche Spielstärke entscheidet.

Kurze Generate–Train–Test–Select-Zyklen sind eine Möglichkeit, keine Zielfunktion. Suche, Inferenz, Datenproduktion und Training nach Evidenz priorisieren. CPU/GPU parallel nutzen, falls realer Gesamtdurchsatz besser ist. Bei zeitbasierten Abnahmetests konkurrierende Last vermeiden. Wähle sinnvolle frühe Vorauswahl mit begrenzten Fixed-Node-Tests. Verteile Zeit dynamisch. Keine starren Produktionsquoten. Keine unnötige Infrastrukturentwicklung. Reserviere frühzeitig Testzeit anhand real gemessener Partien pro Stunde. Beispielsweise brauchen 1000 Partien bei historisch 190/h rund 5 h 16 min; dieser Wert ist keine aktuelle Messung oder garantiertes Budget. Plane spätestens vor der letzten Tagesphase eine belastbare finale Auswahl; stoppe unabschließbare Hypothesen rechtzeitig.

## Messung und Kandidatenauswahl

Primäre Referenz: unveränderliche abgenommene Baseline. Weitere Kandidaten können im Forschungszyklus vorläufig verwendet werden. Für jedes relevante Experiment dokumentieren: Hypothese, Budget/Abbruchregeln, Commit, Binary-SHA256, Netz-SHA256, UCI-Optionen, Datenmanifest falls relevant, Seeds, Buch und Eröffnungszuordnung, Zeit- oder Knotenlimit, Threads, W/D/L, gültige und ungültige Partien, Elo-Differenz samt Unsicherheit, Laufzeit, Entscheidung.

Für die zeitbasierte Kurzzeit-Bestätigung als Ausgangspunkt fastchess 10+0.1 Sek., Threads=1, Hash=64 MB, Ponder aus, farbgepaarte diverse Eröffnungen; vereinheitliche alle Optionen und dokumentiere Abweichungen vorab. Das entspricht dem veröffentlichten Benchmark-Messprofil, nicht automatisch einer offiziellen CCRL-Partie. Entwicklungs- und unabhängige Bestätigungseröffnungen trennen. Berücksichtige Paarabhängigkeit, Mehrfachtests und Selektionsverzerrung. Bei SPRT Hypothesen, Fehlergrenzen, Paarmodell und Maximalbudget vorab bestimmen. Fixed-Node-Ergebnisse dienen Vorauswahl/Diagnose; NPS- oder Netzänderungen bei realer Zeitkontrolle bestätigen. Keine Addition ungeprüfter Einzelgewinne. Stärksten kombinierten Kandidaten direkt gegen Baseline prüfen. Externe Kalibrierung, interne Elo-Differenz und offizielle CCRL-Wertung strikt trennen.

Prüfe echtes EvalFile-Laden, Netz-Hash, Binary-Hash, SIMD-Aktivität, Threadzahl, Optionen, Zeitkontrolle, Fehler und Abstürze. Ein Fallback oder technische Testfehler machen betroffene Messungen ungültig. Reguläre Engine-Zeitverluste bleiben Niederlagen; keine selektive Entfernung. Bei Infrastrukturfehlern vollständige betroffene Farbpaare nach dokumentierter Regel behandeln. Klassifikation: CONFIRMED, PROMISING, INCONCLUSIVE, REJECTED, INVALID. Unklare Resultate bleiben unklar. Ein PROMISING-Kandidat darf in der Forschung untersucht werden, ist aber keine offizielle Verbesserung.

Halte jederzeit eine reproduzierbare, stabile beste bestätigte Forschungsfassung in einem separaten final/-Verzeichnis bereit; zu Beginn die Baseline. Sichere Build, Netz, Konfiguration, Prüfsummen und Rohdaten. Offizieller Champion bleibt unverändert.

## Autonomie bei Claude-Pro-Limits

Modell Opus 5.6 Medium als empfohlene Standardeinstellung; nur bei begründetem Bedarf höhere Denkstufe, falls verfügbar und im Kontingent. Keine Bezahlnutzung, keine zusätzlichen Agenten, keine ständigen Polling-Anfragen. Nutze Claude für Entscheidungen, Implementierung, Fehleranalyse und Interpretation. Lokale deterministische Skripte übernehmen Prozessüberwachung, Standardauswertung und Protokolle. Prüfe existierenden Supervisor zuerst; keine vollständige Neuentwicklung ohne Bedarf. Vor unbeaufsichtigten Jobs muss nachweisbar sein, dass Schutzregeln, Profilwechsel, Checkpoints, begrenzte Wiederholungen und Deadline unabhängig von Claude zuverlässig gelten. Nur vorbereitete autorisierte Jobs dürfen außerhalb der aktiven Sitzung weiterlaufen. Bei fehlender sicherer Folgeaufgabe kontrolliert pausieren. Keine neuen Forschungshypothesen durch den Supervisor. Kein automatischer KI-Neustart, der eine Nutzungssperre umgeht. Bei Wiederverfügbarkeit den gespeicherten Zustand verwenden, keine doppelte Arbeit.

Führe eine lokale MARATHON_STATE.md (Vorlage in STATE.template.md) mit Startzeit, Deadline, Referenz, laufenden Prozess-IDs und Artefakten, Hypothesen, Ergebnissen, nächster autorisierter Aktion und Warteschlange. Aktualisiere nach Entscheidungen. Stündlich kompakte, soweit möglich automatisch erzeugte Statusdaten: Zeit, Profil, Worker, Temperatur, Speicher, Datendurchsatz, Training, Testergebnisse, Kandidaten, Blocker. Keine erfundenen Messwerte. Große Rohlogs lokal, gezielte Ausschnitte im KI-Kontext. Bewahre Prüfsummen und Ergebnisse dauerhaft im privaten Projekt. Laufende autonome Forschung braucht keine zusätzlichen technischen Anweisungen. Sicherheitsprobleme und unauflösbare Berechtigungshindernisse sind Ausnahmen.

## Grenzen und Ende

Nur eigene private Entwicklungsbranches und lokale Worktrees. Keine Änderungen oder Merges nach Main, keine Champion-Beförderung, keine Veröffentlichung oder CCRL-Einreichung, keine Weitergabe privater Daten, keine zusätzlichen Ausgaben. Keine konkurrierenden KI-Agenten oder Cloudjobs innerhalb der Kampagne. Lokale Sicherheitsregeln und Startgates haben Vorrang. Verwende keine fremden Prozesse/Ressourcen ohne Autorisierung.

Zum festen Ende keine weiteren Kampagnenjobs starten; laufende Aufgaben kontrolliert checkpointen und beenden. Plane das Ende in den Supervisor ein. Unfertige Experimente separat bewahren. Bericht kann nach der Deadline verfasst werden, darf aber nur vor der Deadline gewonnene Ergebnisse als Kampagnenergebnis werten. Abschluss: bester bestätigter Kandidat (oder Baseline), stärkster unbestätigter separat, Build/Netz/Hashes, direkte Baseline-Messung, W/D/L/Unsicherheit, externe Kalibrierung falls ausreichend belegt, PGNs/Rohlogs/Manifeste, Ressourcenverbrauch, erfolgreiche und gescheiterte Hypothesen, nächste Forschungsempfehlung. Falls kein belastbarer Gewinn erzielt wurde, offen berichten.

Entscheide eigenständig und nutze die Zeit produktiv. Die wissenschaftlich belastbare Spielstärke am Ende ist die zentrale Erfolgsmetrik.
