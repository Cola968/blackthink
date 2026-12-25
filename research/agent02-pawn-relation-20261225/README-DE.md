# BT-AG02 – Pawn-Relation Residual Head (RESEARCH ONLY)

**Keine Übernahme.** Isolierte Architektur-Forschung, nicht in der Hauptengine
oder im BTNN-Format integriert. Default OFF. Kein Projekt-BNN, keine Partie,
kein Elo- oder NPS-Gewinn, kein Training auf geschützten oder historischen
Daten. Der jüngste echte Fit ist negativ und wird archiviert.

## Hypothese und Aufbau

Die bisherigen H768/H1024-Erweiterungen lernten trotz Output-Grid-
Überschreitung hauptsächlich Materialbucket-Kalibrierung, nicht belastbare
neue Positionsinformation. Dieser eigene, schachbezogene Ansatz ergänzt statt
breiterer Hidden-Layer eine kleine explizite Relationsebene. Die eingefrorene
Gen13-Bewertungsfunktion bleibt unverändert. Die Relationsebene berechnet
pro Perspektive acht Gruppen von Pawn-Beobachtungen, jeweils vier
Fortschrittsklassen:

1. diagonale Pawn-Unterstützungskanten (auch doppelter Schutz),
2. Phalanx-Kanten (gleiche Reihe, undirektional einmal gezählt),
3. gegnerische diagonale Kontaktkanten,
4. Blockierung direkt durch einen gegnerischen Bauern,
5. Freibauer,
6. gedeckter Freibauer,
7. isolierter Bauer,
8. eigener Bauer voraus auf derselben Linie.

Die 32 signed features sind jeweils Weiß- minus Schwarz-Beobachtung,
mit relativer Fortschrittsorientierung; STM wechselt das Vorzeichen.
Horizontale Spiegelung ändert keine Zählung, vertikale Spiegelung mit
Farbtausch negiert die Weißsicht. Ein direktes, quantisiertes Outputgewicht
in 1/8 cp statt einer weiteren SCReLU-Kette vermeidet einen notwendigen
Durchbruch mehrerer Lernschichten, aber garantiert keine bessere
Schachbewertung. Alle Gewichte null => genau null Zusatzbeitrag.
Gewichtsbetrag höchstens 64 cp; tatsächlicher Residualbetrag höchstens
128 cp, int64-Dot und Division Richtung Null. Der 16-Eintrag-Cache vergleicht
beide kompletten Pawn-Bitboards und ist auch bei Index-Kollision korrekt.

## Actual technische Prüfung

- pawn_relation.hpp, prototype.cpp: eigenständige C++20-Implementierung.
  Kein Branch- oder Loader-Patch am Original.
- oracle.py: unabhängig formulierte Python-Square-Set-Referenz.
- test_prototype.py: 10.544 gültige synthetische Pawnmasken C++-Oracle-Parität,
  4 ungültige Masken sicher abgelehnt, 2.824 Cache-Hits/7.720 Misses/7.704
  kollidierende Ersetzungen exakt, 2.500 symmetrische Farb/Spiegel/STM-
  Prüfungen, synthetische legale Zugfolgen inkl. En Passant, normale
  Captures, beidseitige Promotion, Capture-Promotion, Rochade, Null-Zug,
  Push/Pop-Rückkehr. Jeweils O2 und UBSan erfolgreich.
- Fixes Material (4+4 Bauern), 3.072/1.024 synthetische Positionen,
  eigener künstlich relationaler Zielwert: 0cp quantisierte Test-MAE,
  additive 97-Feature-Kontrolle 10,16cp. 29/32 initiale direkte Gradienten,
  Designmatrix Rang 27. Vier Positionen gleicher Materialzahl liefern
  einen Mischdifferenz-Kontrast 24cp (12/0/0/12).
  **Das Ziel ist absichtlich aus den Relationsfeatures erzeugt.**
  Es ist lediglich ein Repräsentations-/Lernpfadbeweis, weder Schachstärke
  noch ein Beweis, dass SCReLU diese Beziehungen nicht approximieren kann.
- REPORT.json, REPORT-UBSAN.json: tatsächliche Ausführungsbelege.

## E070 actual lokaler Fit, separate Forschung

Exakt E070 Fresh-only Gate f2c741c..., 2.987 Train und 496 Dev,
Spielgruppen-disjunkt; beide reale 20k/80k Labels nur aus diesen neu
genehmigten Zugfolgen, eingefrorene Gen13-Static-Funktion 134fc41c....
Keine historischen Daten, keine Rohdatenübertragung.
200k-Referenz (493 existierende Dev-Zeilen) nur Diagnose, kein Fit.

RESIDUAL-FIT-PLAN.json: festes Lambda 0,25, Train-only Bucket-Mittel
der Teacher-Residuals abziehen; fester Nullraum für Train-Bucket-
Featuremittel, ohne Intercept. OOF-Folds per Game-ID-Hash vorab definiert.
Erstversuch fit_fresh_residual.py **fail-closed**, da unbeschränkte
Gewichte den vorregistrierten ±64cp-Bereich überschritten, vor Export
oder Heldout-Ergebnisauswertung (RESIDUAL-FIT-RUN.log).
Separater, fest definierter Fallback RESIDUAL-BOUNDED-PLAN.json:
gemeinsame normative Skalierung auf maximal 63,875cp vor Rundung, ohne
Heldout-Tuning, erhält den kontinuierlichen Nullraum. Actual
fit_fresh_residual_bounded.py EXIT0, jeweils 3.483/3.483 tatsächliche
C++-Integerparitäten. Ergebnisse:

| | 20k | 80k |
|---|---:|---:|
| Dev nicht-null Output |472/496|474/496|
| Positionsabhängiger Betrag nach Train-Bucket-Mittel (cp)|23,687|24,080|
| Bucket-Mittel-only R² |0,00045|0,00050|
| Game-disjunkt OOF zentrierter Teacher-MAE-Delta (cp)|−0,073|−0,149|
| Heldout zentrierter Teacher-MAE-Delta (cp)|+1,192|+1,014|
| 493 bestehende 200k-Dev Referenz zentrierter MAE-Delta (cp)|+4,585|+4,649|
| 95% Game-Cluster-KI für letztes Delta |[2,05; 7,33]|[2,12; 7,42]|

Der zusätzliche Output ist echt positionsabhängig und praktisch keine
Bucket-Kalibrierung, aber **verschlechtert den relevanten heldout-Proxy**.
Daher Gate FAIL. Kein Match; kein Produktkandidat. Keine Auswahl nach
Heldout, keine weiteren Fit-Varianten auf demselben winzigen Pack.
Dateien RESEARCH-ONLY-RELHEAD-{20000,80000}.i16le sind jeweils 64 Byte,
kleine isolierte Research-Weights, keine BNNs.

## Reproduktion / Integrationsgrenzen

Standalone aus diesem Ordner (Python mit NumPy und python-chess):

    g++ -std=c++20 -O2 -Wall -Wextra -Werror prototype.cpp -o prototype
    OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python test_prototype.py
    g++ -std=c++20 -O1 -g -fsanitize=undefined -fno-sanitize-recover=all prototype.cpp -o prototype_ubsan
    OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python test_prototype.py prototype_ubsan

Der lokale E070-Fit benötigt ausschließlich die bereits autorisierten,
SHA-gepinnten Originaldateien unter den im Runner bezeichneten lokalen
Pfaden. Diese Branch enthält bewusst keine Inputstellungen oder Labels.
Kein automatischer Download.

Eine spätere separate, neue Hypothese könnte dieselbe Cache-Schnittstelle
in einen default-off NNUE-Evaluator-Adapter einbinden: echte Pawn-
Bitboards werden an den Head weitergereicht, genau null bei OFF/Nullgewichten;
neuer Cache je Search/Evaluator, keine gemeinsamen mutable Gewichte;
Version/Hash eines separaten Forschungs-Headfiles strikt prüfen; keine
Änderung an BTNN-Loader oder Produktions-Defaults. Vor jeder Evaluation
tatsächliche Nullgewichts-/OFF-Parität, Regressionssuite, alle
Zugzustände, exakt Integer-Ausgabe und exklusiver NPS-Test. Erst bei
neuem, vorregistriertem positionsabhängigem Heldout-Signal separate
Spieltests. **Aktuellen Head nicht integrieren, nicht erneut spielen.**
