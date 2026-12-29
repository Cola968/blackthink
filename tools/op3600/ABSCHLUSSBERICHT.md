# Operation 3600 V5.1 – Abschlussbericht (28.–29.12.2026)

## Ergebnis
Kandidat: Engine n7 (`bf29ae41…`) + Netz g3-e04 (`73fa6381…`), Standardoptionen. Kopie mit Prüfsummen: `final/candidate-g3-e04`. Keine Champion-Beförderung, keine Änderung an main.

| Match (Umfang vorab festgelegt) | S / R / N | Elo (95 %) |
|---|---|---|
| gegen eingefrorene Referenz MAX-A2 + AVG3, 10+0,1, 3.000 Partien | 2162 / 773 / 65 | **+300,7 ± 11,7** |
| gegen Referenz, 60+0,6, 200 Partien | 136 / 62 / 2 | **+281,7 ± 45,3** |
| gegen Stash 37 (Listenwert CCRL Blitz 3421), 10+0,1, 1.000 Partien | 700 / 252 / 48 | **+270,6 ± 20,9** |

Kein Match hatte Zeitüberschreitungen oder Abbrüche. Alle Werte wurden aus den Partiedateien nachgezählt. Interne Elo-Abstände sind kein CCRL-Rating.

Zum Stash-Match: Rechnerisch ergibt es 3421 + 271 ≈ 3692. Das ist keine CCRL-Wertung und kein Nachweis von 3600: nur ein Gegner, kürzere Bedenkzeit als bei CCRL Blitz, großer Abstand, Listenfehler ± 11. Das Match war durch eine Pause unterbrochen; fünf Runden wurden danach neu gespielt, es zählt jeweils die spätere Partie (mit allen 1.008 Partien: +271,6). Ob das Ziel 3600 auf der CCRL-Skala erreicht ist, bleibt offen, bis die externe Kalibrierung gegen acht Engines ausgewertet ist (Nacht 29./30.12.).

## Was belegt etwas gebracht hat
| Schritt | Messung (5+0,05) |
|---|---|
| neue Engine und A4-Netz gegen Referenz | +217,4 ± 17,4 (1.000) |
| 27 Mio. eigene Stellungen aus der Nacht | +63,7 ± 17,8 (452, früher Stopp) |
| Nachtraining mit entschiedenen Stellungen | +21,2 ± 12,8 (822, früher Stopp) |
| 12 Mio. frische Stellungen vom stärkeren Netz | +15,6 ± 11,0 (1.158, früher Stopp) |

Früh gestoppte Matches überschätzen eher; die Werte dürfen nicht addiert werden.

## Was nichts nachweisbar gebracht hat
Größeres Netz H1024 −11,7; kleineres H512 −6,7 ± 9,6; mehr Schlagzüge in der Ruhesuche −1,2 ± 10,8; SPSA-Runde 2 +4,5 ± 8,2 (2.000); Mattführungs-Term +1,7 ± 11,7; acht weitere Durchgänge auf denselben Daten −1,5 ± 9,8; HindDown aus +9,0 ± 16,7 und HistFut aus −2,1 ± 16,6 (je 500, zu klein für eine Aussage); Geschwindigkeitsumbau +0,2 %.

## Offene Punkte
- Endspieltechnik: KBN-K 1/40, KQ-KR 11/40 gewonnen (20.000 Knoten).
- SeNeg und AlphaDec wurden nicht getestet.
- Frische Daten waren der stärkste Hebel, längeres Training auf alten Daten nicht: Der nächste Zyklus sollte mit dem neuen Netz Daten erzeugen.
