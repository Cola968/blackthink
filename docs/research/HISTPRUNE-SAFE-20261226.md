# HistPruneSafe: Absicherung und Test (26.12.2026)

Der Owner hat den Stopp am 26.12. im Chat für genau diesen Punkt aufgehoben: HistPrune absichern und gegen MAX-A2 testen. RESEARCH_ONLY, keine Default-, Main- oder Champion-Änderung.

## Änderung
Branch claude/search-histprune-safe-20261226, Commit 6134f14e (Basis bc40eb68). Neue UCI-Option HistPruneSafe, Voreinstellung 0. Mit 1 überspringt HistPrune keine schachgebenden Züge und ist im Mattfenster aus (gleiche Bedingungen wie Futility).

## Prüfung vor dem Test
- Regressionstest histprune_check: HistPrune=1 übersieht ein Matt in 1 (Score -948), mit HistPruneSafe=1 wird es gefunden (31998). ctest 13/13.
- Option aus: Zug, Score, Knoten und Tiefe identisch zum bisherigen Messbinary (Defaults 10/10, MAX-A2 10/10, 300.000 Knoten); 8.622.163 Knoten auf 30 Stellungen, Tiefe 13, wie bisher.
- Häufigkeit (30 Eröffnungsstellungen, Tiefe 13, MAX-A2): 578.961 Züge durch HistPrune übersprungen, davon 2.366 schachgebend (0,41 %), 1 sofortiges Matt, 0 im Mattfenster. Mit Option an 8.605.102 Knoten (-0,2 %). Nur Eröffnungen; Mittel- und Endspiel nicht gemessen.
- tests/test_default_off_options.py meldet 9/10, weil es `quit` sofort sendet und so die Suche abbrechen kann; der Vergleich oben wartet auf bestmove.

## Vorab festgelegter Test
- HistPruneSafe=1 gegen 0, dasselbe PGO+LTO-Binary (sha256 8f083d1248b65ad011810b31ae9de51950f098047466cf636b0d221c8399256c, Profil mit beiden Werten trainiert), sonst MAX-A2, Netz Gen13 (134fc41c…).
- 10+0.1, Hash 64, 1 Thread, 3 parallel, 3000 Paare / 6000 Partien, 3000 frische Eröffnungen (sha256 42047b84625852427201b848f8e8c0a7a4dda9a63647061bc76c20d33c67756b), kein vorzeitiger Stopp, keine Verlängerung.
- **Gewinn bestätigt**, wenn das gepaarte 95-%-Intervall ganz über 0 liegt. **Kein nennenswerter Verlust belegt**, wenn die Untergrenze über -5 Elo liegt. Sonst offen.
- Erwartete Genauigkeit etwa ±4,7 Elo. Wegen der geringen Häufigkeit ist eher kein messbarer Gewinn zu erwarten.
- Skript: tools/gen17/night17.sh.
