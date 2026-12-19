# Bestehenskriterien R0/R3 und Paketprüfungen – zur Freigabe VOR dem ersten Match (Vorschlag, nicht erteilt)
Eingefrorene Kombination: Exe `af5fc64c1bc429e48ba3198ec813bfa2ec00a8af1e6291ea941dd65210c3dbb6` + Netz A11W `dbf0e5be384abd5a3a49522081229fffb179568844c9ac6e702e9939fe512734` + Paket-Defaults (Singular=1, Hash 16 Default; Matches mit Hash 64, 1 Thread). Kein Kriterium wird nach Ergebnissen geändert; die Auswertung ist `tools/n6_release_eval.py` (Konstanten fest).
## Auswertung (für alle Matches gleich)
`tools/sprt.py`: gepaarte Eröffnungen (`balanced_8ply.txt`, jede Eröffnung mit beiden Farbzuordnungen = ein Paar), Pentanomial-Verteilung der Paar-Punkte (0, 0.5, 1, 1.5, 2), Elo und 95-%-Konfidenzintervall daraus, 10+0.1, `--no-sprt-stop` (feste Paarzahl, kein Abbruch bei Zwischenstand), Forfeits getrennt gezählt. Relative Elo gegen genau diesen Gegner; keine Umrechnung in absolute oder CCRL-Elo.
## Vorschlag der noch offenen Kriterien (E2)
| Test | Paare | Besteht, wenn (alle) |
|---|---|---|
| R0 Paket vs eingefrorener Champion A8F | 200 | untere 95-%-Grenze > 0; 0 Zeitüberschreitungen/Abstürze des Kandidaten; alle 200 Paare vollständig |
| R3 Paket vs N5.1 (Produktions-Exe) | 100 | Punktschätzung ≥ 0 **und** untere 95-%-Grenze > −30 Elo; 0 Zeitüberschreitungen/Abstürze des Kandidaten; alle 100 Paare |
Hinweis Trennschärfe (Prognose, keine Messung): bei 100 Paaren ist das 95-%-Intervall typisch etwa ±40–50 Elo breit; R3 kann das −30-Kriterium nur bei einer Punktschätzung von rund +15 oder mehr erfüllen. Eine Verlängerung nach dem Ergebnis ist nicht vorgesehen; ein verfehlter R3 gilt als nicht bestanden und wird Ihnen mit Evidenz zur Entscheidung vorgelegt (keine nachträgliche Verlängerung). Wenn Sie vorab eine Verlängerung auf 200 Paare für R3 wünschen, bitte jetzt festlegen.
## Paketprüfungen (Pflicht, ohne Toleranz) – vor R0/R3
Identität (Exe-/Netz-Hash gleich Soll; Netz = A11W-Champion), Autoload = explizites EvalFile (8 Stellungen, Tiefe 9, 0 Unterschiede in Bestzug/Score/Knoten), Autoload ≠ klassisch, Warnung bei fehlendem und beschädigtem Netz, keine Warnung bei gültigem Netz, `n6_qa.py` perft/proto/options 100 % PASS.
## Nach R0/R3 (Pflicht ohne Toleranz)
Matt-/Remis-/Bullet-Regression: 0 Fehler. Mehrthread (Threads 2 und 4, Helper-Histories): kein Absturz/Hänger, legale Bestzüge in allen Läufen. NPS/Time-to-depth: dokumentiert (kein Gate vorgeschlagen; Sie entscheiden, ob ein Mindestwert gelten soll, E2b). Existierende Projekt-Gates (504/515, E3) unverändert.
