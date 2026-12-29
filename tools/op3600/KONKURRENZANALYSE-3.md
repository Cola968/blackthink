# Vergleich mit ähnlichen GitHub-Projekten (30.12.2026, nachts)
Quellen: README und Versionshinweise von PlentyChess, Integral, Stormphrax, Viridithas, Berserk, Reckless, Halogen, Obsidian, Alexandria, Koivisto, Stash, Arasan. Nur Beschreibungen gelesen, kein fremder Quellcode, nichts übernommen. Elo-Angaben der anderen sind deren eigene Messungen, Wertungen aus ihren README-Tabellen.

## Unterschiede
| Punkt | Blackthink | Andere |
|---|---|---|
| Trainingsstellungen | rund 165 Mio. erzeugt, G3 zuletzt mit 53 Mio. trainiert | PlentyChess über 15 Mrd., Integral 16,7 Mrd. (ungefiltert): rund das Hundertfache |
| Angriffsmerkmale im Netz | keine | PlentyChess, Integral, Stormphrax, Viridithas, Berserk. Viridithas beim Umstieg: +27,4 ± 7,9 bei festen Knoten (ohne Tempoverlust) |
| Bauernpaare, 50-Züge-Zähler als Eingabe | keine | Bauernpaare: PlentyChess, Integral, Stormphrax, Viridithas; Zähler: Integral |
| Netzform | 768 -> 16 -> 32 -> 1, 8 Ausgabe-, 8 Königs-Buckets | Integral: gleiche Schichten, 768 breit, 16 Königs-Buckets, dazu die Merkmale oben. Berserk: nur 512 breit |
| Knoten je Datenzug | 5.000 | Integral: überwiegend 20.000 („soft nodes“) |
| Prüfung | 500-1.400 Partien, 5+0,05 | oft 5.000-77.000 Partien, zusätzlich 40+0,4; gemeinsame Rechnerpools (OpenBench) |
| Trainer | AdamW | meist Bullet; Viridithas: Ranger statt Adam +9,0 ± 3,9 |

Daraus folgt nicht, dass uns ein breiteres Netz fehlt: H1024 brachte uns nichts, Integral und Berserk bleiben bei 768 und 512.

## Wie lange andere von unserem Niveau aus brauchten (CCRL Blitz)
Stormphrax: 3561 (12/2023), 3619 (6/2024), 3674 (10/2024), 3719 (6/2025). Reckless: 3500 (8/2024), 3765 (8/2025). Halogen: 3530, 3629, 3684 (Versionen 12-14).
Rund 160 Elo dauerten also etwa 7 bis 18 Monate, meist mit gemeinsamer Rechenleistung. (Reckless: gleichmäßig verteilt gerechnet.)
Stormphrax 6.0 (+55) nennt als wichtigsten Grund einen behobenen Fehler in der Datenerzeugung und komplett neu erzeugte Daten.

## Folgen für Operation 3700
1. **Angriffsmerkmale vorziehen.** Sie lassen sich aus den vorhandenen Stellungen berechnen, neue Daten sind dafür nicht nötig. Zuerst nur die Machbarkeit: eigenes Merkmalsschema, H768 mit und ohne, gleiche Daten und Schritte; danach Match bei festen Knoten mit einfacher, langsamer Berechnung. Nur bei klarem Gewinn die schnelle Fassung bauen. Risiko: 53-165 Mio. Stellungen könnten für so viele Merkmale zu wenig sein; Tempoverlust.
2. **Generator zuerst prüfen** (Zug und Wert aus verschiedenen Suchstufen), bevor viele neue Daten entstehen.
3. Knoten je Datenzug: Rams Vergleich 2,5/5/10/20 Tsd. abwarten; eigene Studie fand 10 gegen 2,5 Tsd. nur +5,3 [-3,6, +14,3].
4. Wichtige Gewinne zusätzlich bei längerer Bedenkzeit und extern bestätigen.
5. Datenmenge bleibt langfristig nötig: 100 Mio. je Kampagne schließen eine Lücke von Milliarden nicht. Deshalb Vorrang für Fehler und Netzwissen.
