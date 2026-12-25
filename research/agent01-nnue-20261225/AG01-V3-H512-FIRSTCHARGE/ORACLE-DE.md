# Blackthink Oracle, H512 V3

Privater Forschungszweig, Bezug [#57](https://github.com/Cola968/blackthink/issues/57#issuecomment-8076725230). Stand 25.12.2026. Nur für den separat zugelassenen V3_NORMAL-Strom von Blackthink Gen13/MAX-A2. Keine Trainingsfreigabe, keine Fremdlabels, kein Zugriff auf den Nutzer-PC. Alle Eingabedateien bleiben am bereits autorisierten Rechner.

## Zwei verschiedene Prüfungen

* Der [Teacher-Vergleich von AG05](https://github.com/Cola968/blackthink/blob/9a559b1408751061b627126210368bf0139fb8c3/research/agent05-dataforge-20261225/v3/teacher_compare_v3.py) verwendet eine vorab definierte Stichprobe mit maximal 768 Stellungen, je eine pro Partie. Der 200k-Lauf aus demselben Gen13 dient als korrelierte Referenz. Die Auswertung des 20k/40k-Vergleichs bleibt unabhängig vom Training. Kein Austauschen von IDs. 80k nur bei eigener Freigabe und nur als bedingter Vergleich.
* [AG01](https://github.com/Cola968/blackthink/blob/0887aa914bdd89edca84db941fbc590835e6fb39/research/agent01-nnue-20261225/AG01-V3-H512-FIRSTCHARGE/dev_gate.py) prüft beide fertigen H512-Netze auf **allen** 2.500–3.000 Validierungszeilen in der SHA-Reihenfolge des Trainingsplans. Mehrere Stellungen derselben Partie bleiben für die Unsicherheit gruppiert. Die kleine Datei direkt einzusetzen scheitert an Anzahl und IDs. Dieses Werkzeug berechnet bei Bedarf nur die fehlenden Referenzen und hält die Originaldatei unverändert. Schon vorhandene vollständige, geprüfte Lösung hat Vorrang. Keine doppelte Berechnung.

## Anwendung am freigegebenen Host

Linux, Python 3.11+, bestehendes python-chess. Keine neuen Python-Pakete im Worker nötig, wenn die AG05-Umgebung bereits funktioniert. Kommandos aus diesem Ordner, absolute Pfade. Vor dem Blick auf Netzresultate Daten-, Ressourcen- und Review-Vertrag festlegen. Plan und Verify lesen lokal. Nur Execute startet den bereits vorhandenen, auf SHA-256 geprüften Einzelkern-Teacher.

1. Unveränderten AG05-Ablauf inklusive unabhängig geprüfter Herkunft, 20k-Labels, 200k-Stichprobe, Admission und AG01 night_plan durchführen. Unabhängige JSON-Prüfbelege verwenden, keine Konsolentexte. Keine geschützten Tests auswerten. Vorhandene Sperren und Zeitmessungen respektieren.
2. Diagnose ohne zusätzliche Suchknoten (Variablen zeigen auf reale, bereits geprüfte Dateien):

```bash
args=(--root "$ROOT" --plan "$PLAN" --label-verify "$LV" --devref-verify "$DV" --gate-sha "$GATE_SHA")
python3 -B oracle_reference.py "${args[@]}" --mode plan
```

Der Plan bindet die komplette Mitgliedschaft an AG01 und das ursprüngliche Teilpanel an die AG05-Prüfbelege. Quelle ist immer FULL-HISTORY.jsonl mit vollständigem legalem Replay. 3.000 Dev-Zeilen minus 768 bereits exakt bewertete Zeilen würden maximal 446.400.000 zusätzliche Knoten kosten. Maßgeblich sind die tatsächlichen Zeilenzahlen im Plan. Bei verworfenen 200k-Zeilen im zugelassenen Panel, Mattwerten, falscher Tiefe, fehlenden Vergleichen oder unklaren Berechtigungen ist kein vollständiger Vergleich möglich. Keine Wiederholung mit ausgesuchten Ersatzzeilen. Ursachen und schon verbrauchte Knoten inklusive abgewiesener Chargen separat berichten. Vollständige Abdeckung und eventuelle Alternativstudie vor Sichtung der Ergebnisse klären.

3. Nur nach unabhängiger Prüfung durch AG07 und tatsächlicher Zuteilung durch Ram. Separater lokaler 0-€-Auftrag, ein Thread. Der Koordinator bindet die Codeversion und den Plan über den ausgegebenen spec_sha256. Pflichtfelder im extern ausgestellten Lease stehen in oracle_reference.compute, darunter machine_lease_id, expires_utc (UTC), spec_sha256 und out (absoluter Pfad zu ROOT/day25-expansion/oracle-v3-full-dev200k). Lease-Datei und SHA aus der Koordination beziehen. Nie selbst aus dem Plan eine Genehmigung erstellen.

```bash
OMP_NUM_THREADS=1 python3 -B oracle_reference.py "${args[@]}" --mode execute --lease "$LEASE" --lease-sha "$LEASE_SHA"
python3 -B oracle_reference.py "${args[@]}" --mode verify
```

Verify schreibt nur JSON auf stdout. AG07 prüft Rohdaten, Reihenfolge, Laufbelege und Suchprotokolle unabhängig und sichert das JSON unverändert für den Koordinator. Verify selbst erteilt keine Freigabe. Ein kompletter Präfix aus 32er-Chargen kann unter erneut gültiger Zuteilung wiederverwendet werden. Offener Marker, Lücke oder Konflikt erfordern Untersuchung. Keinen weiteren Lauf auf demselben Pfad anfangen. Abbruch mit unbekannter Rechenzeit als solchen melden.

4. Nur bei dokumentierter vollständiger Prüfung des Ergänzungslaufs. Der Dev-Lease von AG01 muss zusätzlich oracle_independent_review_pass=true und oracle_verification_sha256 (SHA der geprüften Verify-Ausgabe) enthalten. dev_reference_sha256 bindet die vollständige Datei. Bei dev_gate.py weiterhin den originalen kleinen Beleg als --dev-reference-receipt "$DV" angeben. Als --dev-reference die neue Datei ROOT/day25-expansion/oracle-v3-full-dev200k/FULL-DEV.jsonl verwenden und --oracle-root "$ROOT" --oracle-label-verify "$LV" --oracle-verification "$VERIFICATION" ergänzen. Das prüft erneut sämtliche Zeilen und den ursprünglichen, unveränderten Zulassungsbeleg. Der alte Pfad ohne Zusatzoptionen verlangt weiterhin eine exakt passende Komplettdatei. Keine Änderung der bestehenden Zwei-Seed-, Export-, Fehler- oder Elo-Kriterien. Für Checkout und lokale Worker sind die Verzeichnisnamen E077-SCALE/E077-STORAGE bzw. e077-data-scale/e077-storage-guard unterstützt.

## Optionale Auswertung der Labelqualität

```bash
python3 -B oracle_qualify.py --root "$ROOT" --verify40 "$V40" --sha40 "$SHA40"
# Nur wenn der separate 80k-Versuch ebenfalls verifiziert wurde
python3 -B oracle_qualify.py --root "$ROOT" --verify40 "$V40" --sha40 "$SHA40" --verify80 "$V80" --sha80 "$SHA80"
```

Als Eingabe den verifizierten JSON-Bericht von teacher_compare_v3.py --mode verify mit seinem extern geprüften Hash verwenden. Die Hauptmetrik folgt dem [AG06-Protokoll](https://github.com/Cola968/blackthink/blob/f4c9b96f56849b3243c52afc6827160c94f87e5f/research/agent06-engine-research-20261225/TEACHER-QUALIFICATION-V3-20261225.md). Mindestens 512 gemeinsame Partien, mindestens 5 cp weniger mittlerer absoluter Fehler und obere Grenze des gepaarten 95-%-Intervalls unter null, keine Verschlechterung bei gekappten Werten oder weichen Zielen. Die Vorzeichenquote wird hier zusätzlich konservativ auf jede Abnahme geprüft. Materialgruppen fehlen in den einzelnen AG05-Ergebniszeilen. Phasen- und Materialverzerrung gesondert untersuchen. Es gibt keine automatische Freigabe. Optional messen wir in beiden vorab festgelegten Gruppen die **zusätzliche** Änderung von 40k auf 80k. Keine Verallgemeinerung auf alle Stellungen.

## Getesteter Umfang

```bash
python3 -B test_night_plan.py
python3 -B -m unittest -v test_oracle_reference test_oracle_qualify
```

Synthetische Prüfungen mit Python 3.12 und python-chess 1.11.2, keine externen Gewichte, kein fremder Engine-Code übernommen. Das Testszenario nutzt temporäre Dateien, legale Zugfolgen und einen simulierten Teacher. Es prüft insbesondere die 768→2.500-Zuordnung, Ausschlüsse, Reihenfolge, verändert übergebene Inhalte, Abbruch, Fortsetzung und beide Seeds. Reale Laufzeit, Qualitäts- und Spielstärkeergebnisse bleiben offen. Kein Automerge und kein Championwechsel.
