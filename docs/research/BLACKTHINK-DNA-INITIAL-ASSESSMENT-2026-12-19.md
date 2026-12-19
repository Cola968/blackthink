# Blackthink DNA — erste Bestandsaufnahme (2026-12-19)

## Umfang und Quellen

Diese erste Auswertung ist eine Quellen- und Artefaktprüfung, keine neue Engine-Suche. Ich habe die Claude-DNA-Planung und die vorhandenen Profilberichte auf `claude/n6-nnue-repair` gelesen:

- Planung: `docs/research/BLACKTHINK-DNA-PLAN.md`, Blob `2b86e52c038775083f3197b383a318d44f54a414`.
- Profil: `docs/V0.5/N6-PERSONALITY-PROFILE-2026-12-17.md`, Blob `b5341ff1894e29234dd4fd84277353c7ad017bd3`.
- Zusatz/Opferheuristik: `docs/V0.5/N6-PERSONALITY-RECORDS-2026-12-17.md`, Blob `6fda727f777fd7f814f08751460bf5bc46307087`.
- A6F/A8F-Partieanalyse: `docs/V0.5/N6-A8F-GAME-ANALYSIS-2026-12-17.md`, Blob `1c13b566ef85ff715b5de7adbeb73e1fe16bcffd`.
- Stärkehistorie: `docs/V0.5/N6-ELO-DEVELOPMENT-2026-12-18.md`, Blob `e7a7cb49a5a0957161f7d0a46178292121aa6128`.

Der DNA-Plan ist eine sinnvolle Vorarbeit; insbesondere die Trennung von Zugstatistik, Qualitätsbewertung und nicht verifizierter Opferabsicht sollte erhalten bleiben. Das Dokument sagt zu E1–E4 ausdrücklich „plan only“. Die älteren A5/A6F/A8F-Profilzahlen existieren dennoch in den Profilberichten: sie sind frühere, bereits berechnete Ergebnisse, nicht von mir neu reproduziert.

## Verfügbarkeit und Zuordnung

Der Profilbericht beschreibt 18 externe Match-PGNs, insgesamt 1.800 Partien: A5, A6F und A8F, je 6 Gegner × 100 Partien, 10+0,1, ein Thread, 64 MB Hash, 50 farbvertauschte Eröffnungspaare je Gegner. Die ersten 8 Halbzüge waren festgelegt; Zugpräferenzen werden ab Halbzug 9 gemessen. Die Stilwerte werden erst je Gegner und dann gleichgewichtet über die sechs Gegner gemittelt.

Die Berichtstexte nennen A5/A6F/A8F und den Matchaufbau, enthalten aber keine Binary- oder NNUE-SHA-256-Zuordnung für jede Partie. Die referenzierten PGNs, JSON-Metriken und Scan-Rohdaten unter `artifacts/n6-a8f-games/`, `artifacts/n6-personality/` und `artifacts/n6-a8f-analysis/` sind in diesem Arbeitsstand nicht vorhanden. Auch `gen2-run/` fehlt lokal. Die vorhandenen Berichte reichen daher für eine vorläufige Generationenbeschreibung, nicht für die verlangte hashbasierte Neu-Zuordnung.

Der lokale Ordner `lichess/pgn/` enthält 338 PGNs (3.582.389 Bytes). Mein Header-Scan fand in keinem eine `Engine`- oder `Annotator`-Kennzeichnung; Zeitkontrollen und Terminierungen sind gemischt. Ich ordne diese Partien deshalb sämtlich als **unassigned** ein und verwende sie nicht für Vergleiche zwischen Netzen.

| Stand | Belastbar vorhandene DNA-Daten | Hash-/Konfigurationszuordnung |
|---|---|---|
| A5 | 600 externe Partien im Bericht | Generation benannt; Binary/Netzhash in verfügbarer Evidenz nicht belegt |
| A6F | 600 externe Partien und berichteter Stockfish-Scan | Generation benannt; Binary/Netzhash nicht belegt |
| A8F | 600 externe Partien und berichteter Stockfish-Scan | Generation benannt; Binary/Netzhash nicht belegt |
| N5.1, H512-25M, C4, Gen6/7, Gen9, A10W, A11W, Gen12 c0/v1/v2/v3 | Kein generationübergreifendes DNA-Profil mit PGNs/Rohmetriken im verfügbaren Arbeitsstand | Nicht zugeordnet |
| lokale Lichess-PGNs | 338 Dateien, gemischte Kontrollen | Alle unassigned |

Der jüngste ausgewertete DNA-Plan-Commit auf Claudes Branch ist `eb92598` (19.12., Plan zu Stash-Analyse und Queue6). Er enthält noch keinen neuen DNA-Messdatensatz. Die Stärkehistorie vom 18.12. bezeichnet A8F als Champion; ein anderer Status am 19.12. nennt A10W+Singular als Referenz und A11W als vorläufig. Ohne aktuellen Scheduler-/Champion-Manifest ist der heutige Champion und der Gen12-Fortschritt nicht eindeutig feststellbar. Diese Statusstände dürfen nicht zu einer einzigen Generationstabelle zusammengezogen werden.

## Was die vorhandene Stichprobe tatsächlich nahelegt

Die folgende Tabelle übernimmt die bereits veröffentlichten, opponent-normalisierten Werte. Die Werte sind **deskriptiv**. Der Bericht liefert für diese Kennzahlen keine Bootstrap- oder Wilson-Intervalle; ich ergänze keine künstlichen Konfidenzintervalle.

| Kennzahl je 100 freie Blackthink-Züge bzw. je Partie | A5 | A6F | A8F |
|---|---:|---:|---:|
| Punkte gegen sechs Gegner | 0,24 | 0,34 | 0,35 |
| Schläge je 100 freie Züge | 15,9 | 15,0 | 14,6 |
| Schachgebote je 100 freie Züge | 8,6 | 9,2 | 9,8 |
| Bauernzüge je 100 freie Züge | 16,9 | 15,6 | 15,4 |
| mittlere Mobilität, Züge 10–30 | 35,3 | 36,0 | 35,8 |
| heuristische Materialdefizit-Ereignisse/Partie | 3,6 | 3,4 | 3,5 |
| solche Ereignisse, nach 8 Halbzügen nicht zurückgewonnen/Partie | 1,55 | 1,28 | 1,18 |
| mittlere Partielänge in Halbzügen | 158 | 169 | 174 |

**Vorläufige Interpretation:** A5 zeigt mehr Bauernzüge, Schläge und Materialdefizit-Ereignisse. A8F gibt häufiger Schach, spielt längere Partien und hat weniger später nicht ausgeglichene Materialdefizite. Das passt eher zu einem etwas geduldigeren, schachorientierteren Stil als zu mehr roher Aggression. Es beweist weder Initiativeverständnis noch Opferqualität. Die Defizitzählung kann Abtauschfolgen mehrfach zählen und ist ausdrücklich nur eine Obergrenze für mögliche Opfer.

Der zusätzliche „strenge Opfer“-Heuristiklauf meldete 333/274/277 Ereignisse für A5/A6F/A8F. In Partien mit solchen Ereignissen lag die berichtete Punktequote nur bei 0,074/0,157/0,137. Die Heuristik klassifiziert daher offenbar überwiegend schlechte Materialverluste oder nicht bewertete Motive, nicht nachgewiesene kreative Opfer. **Die Frage „wer opfert am häufigsten und am besten?“ ist mit den vorhandenen Daten nicht beantwortet.**

A8F erreichte laut Bericht ein Endspiel in 71 % der Partien (A6F 75 %, A5 74 %). Die Punktequote in den so klassifizierten Endspielen lag bei 0,335/0,327/0,202. Das ist ein Hinweis auf bessere Endspielergebnisse von A8F gegenüber A5 in dieser Stichprobe, aber keine isolierte Messung der Endspielpräzision: Gegner, Stärkeverteilung und die Auswahl der Endspiele wirken mit. Eine Endspiel-Suite oder gepaarte Endspielprüfung liegt hier nicht vor.

## Unabhängige Partieanalyse und Grenzen

Der vorhandene A6F/A8F-Scan nutzte Stockfish mit 8.000 Knoten pro Blackthink-Zug. Im Bericht über A8F gegen Sonnet/Opus/Fable:

- 174 von 199 Niederlagen hatten vor dem definierten „turning move“ keinen einzelnen Verlust von mindestens 150 cp.
- Der erste Verlust von mindestens 50 cp lag median ungefähr bei Zug 18; der anhaltende Nachteil setzte median um Zug 27 ein.
- Viele Verluste sind somit laut diesem begrenzten Scan eher ein schleichender Rückstand im Mittelspiel als ein einzelner taktischer Einsteller.
- Auf einer Stichprobe von je 300 Stellungen aus später verlorenen bzw. remis gehaltenen Partien bewertete A8F die verlorenen Stellungen im Mittel 53,2 cp günstiger als Stockfish; bei den späteren Remispartien betrug die Differenz 34,3 cp.

Das ist **unterstützende, nicht kausale Evidenz** für überoptimistische Bewertungen in stillen Mittelspielstellungen. Der 8k-Stockfish-Scan ist ein verrauschter Richter, die Skalen sind nicht kalibriert, und die Auswahl nach späterem Partieergebnis verzerrt den Vergleich. Die Berichte selbst kennzeichnen diese Einschränkungen. Stash wurde laut vorhandenem Profil für diese DNA-Analyse noch nicht als Analyseengine ausgewertet.

## Antworten auf die Stilfragen

1. **Heutiger Stil:** Die vorhandene A8F-Stichprobe wirkt etwas geduldiger und schachorientierter als A5, mit längeren Partien und weniger nicht zurückgewonnenem Materialverlust. Ein robustes Profil des heutigen Champions ist mangels aktueller, hashzugeordneter Partien nicht vorhanden.
2. **Am aggressivsten:** A5 hat die meisten Bauernzüge/Schläge; A8F hat die meisten Schachgebote. Ohne unabhängige Stärke- und Unsicherheitsauswertung gibt es keinen eindimensionalen Sieger.
3. **Opfer:** Keine Generation hat nachgewiesene gute Opferquote. Der bestehende Detektor zählt überwiegend Ereignisse mit schlechter Punktequote.
4. **Endspiel:** A8F hat in den berichteten erreichten Endspielen die beste Ergebnisquote; „höchste Präzision“ ist unbewiesen.
5. **Selfplay-Drift:** A5→A8F zeigt einige Stilverschiebungen, aber keinen kausalen Nachweis, dass Selfplay konservativer macht. Es fehlen dieselben Metriken für A10W/A11W/Gen12 und ein passender Selfplay-PGN-Datensatz.
6. **Netzunterschiede:** Die berichteten Unterschiede betreffen Frequenzen und Ergebnisdaten, nicht kontrollierte Wahl zwischen gleichwertigen Zügen. Daher ist derzeit nicht bekannt, welche Generation bei objektiv ähnlichen Zügen Angriff, Prophylaxe, Vereinfachung oder Opfer bevorzugt.
7. **Stil ohne Spielstärkeverlust:** Zuerst pro Merkmal messen und nur in stabilen Gleichstandsbereichen eine optionale, standardmäßig deaktivierte Präferenz untersuchen. Nicht den Eval-Score pauschal für Material, Angriff oder Opfer verschieben. Jede Änderung braucht eine unabhängige Stiländerung **und** einen Nichtunterlegenheits-/Stärkevergleich.
8. **Stärken/Schwächen:** Die Stichprobe zeigt gute A8F-Ergebnisverwertung, wenn eine Stellung deutlich gewonnen ist (130 entsprechende Spiele: 107 Siege, 21 Remis, 2 Niederlagen), aber fast keine Rückkehr aus deutlich schlechteren Stellungen (299: 1 Sieg, 6 Remis, 292 Niederlagen). Zusammen mit dem langsamen Mittelspielverlust ist stille Positionsbewertung ein wichtiger Prüfbereich. Diese Quoten beruhen ebenfalls auf einem 8k-Scan und Spielresultaten, nicht auf einer vollständigen Fehlerfreiheitsmessung.

## Nächster sinnvoller Arbeitsschritt

Vor einer 5.000-Stellungen-Auswertung müssen die referenzierten PGNs, die Holdout-Ausschlusslisten, die Match-/SPRT-Manifeste und die Generation-/Hash-Historie im DNA-Analysebereich verfügbar sein. Der bestehende Plan legt bereits einen guten Schutz fest: Identität erst bei zwei unabhängigen Quellen; sonst **unassigned**. Danach kann zuerst eine kleine, gespeicherte Stichprobe aus den vorhandenen Spielen mit geschichteter, gegner- und farbgepaarter Auswertung erstellt werden. Keine zusätzliche Stockfish-/Stash-Suche oder MultiPV-Abfrage läuft ohne das koordinierte CPU-Fenster.

**Keine Engine-, NNUE-, Trainings-, Champion- oder Holdout-Datei wurde geändert. Keine neue Analyseengine- oder Stash-Analyse wurde gestartet.**
