# NNUE-Codeaudit, 23.12.2026

Branch `claude/research-nnue-20261223` (Basis `claude/n6-nnue-repair` @ d7a15bb0). Kein Stärketest, keine Änderung an Engine-Code oder -Defaults.

## Umfang

- **Gelesen:** `src/nnue.{hpp,cpp}`, `src/evaluator.cpp` (beide Linien, als Diff), EvalFile-Pfad in `src/uci.cpp`, `tools/nnue_train.py`, Teile von `tools/nnue_export.py` und `tools/nnue_pack.py`, `n6_stream_data.py`, `n6_wdl_policy.py`, `n7_overfit.py`, `n6_widen_nnue.py`, `n7_fold_virtual.py`, `n7_arch_check.py`, `n7_h768v2.py`, `n7_v3_tests.py`, `n7_autopilot.py`.
- **Nicht geprüft:** `nnue_data.py`, `nnue_rescore.py`, C++-Selbstspiel-Datenerzeugung, C++-NNUE-Tests, Suchcode. Such- und übrige C++-Tests liefen nicht.
- **Ausgeführt (Linux, dieser Branch):** CTest `nnue`, `nnue_kb`, `nnue_train` (mit Engine), `uci`, `n6_widen`, `n6_stream_data` 6/6 bestanden; dazu die neuen Python-Tests.
- **Nicht prüfbar:** `tools/nnue_train_fast.py` liegt auf keinem Branch. Mit ihm liefen H768 v2 und die V3-Planung. Ob er sich im Rechenweg von `nnue_train.py` unterscheidet, ist offen.

## Befunde

| # | Befund | Beleg | Stand |
|---|---|---|---|
| A1 | Zwei unvereinbare Linien: `n6-nnue-repair` trainiert/exportiert BT-A3 und H1024, seine Engine lädt nur Feature-Set 1/2. `n7-overdrive-max` (MAX-A2) lädt BT-A3, aber nur bis H512 (auch sein Exporter). BT-A3 plus H1024 fand sich nur auf `codex/n7-wide-nnue-runtime-20261221`. | Diff der Quellen | offen; vor jedem H768-Match Engine-Commit festlegen |
| A2 | F6: `clip_` begrenzte `ft` und `vft` getrennt, die exportierte Summe konnte ±3,96 erreichen; der Lader kann das Netz dann ablehnen. | `nnue_train.py`, `nnue.cpp` (Akkumulatorschranke) | **behoben**, Test `tools/test_virtual_features.py` bestanden; das Falten lehnt alte Überschreitungen ab |
| A3 | Plateau-Senkung der Lernrate wiederholte sich in jeder Epoche innerhalb des Rauschbands. Nur mit `--lr-plateau-patience > 0` (Default 0). | `n7_overfit.py` | **behoben**, Test schlug vorher fehl und besteht jetzt |
| A4 | F5: Validierung überschneidet sich mit dem Training. `nnue_pack` entfernt exakte Duplikate nur innerhalb eines Packs, ohne Spiegelungen; beim Zusammenlegen mehrerer Packs greift das nicht. | `nnue_pack.py` | für A/B-Läufe in `tools/kaggle_h512_ab.py` abgefangen; allgemeiner unabhängiger Testsatz fehlt weiter |
| A5 | F7: unbekannter `needs`-Eintrag bleibt für immer `queued`; Code seit dem Befund unverändert. | `n7_autopilot.py` `step()` | offen, betrifft nur den Windows-PC |
| A6 | Ein abgelehntes Netz spielt klassisch weiter und meldet das nur als `info string` (Teil von F2). Jede Messung muss `EvalFile loaded` prüfen. | `uci.cpp` | offen |
| A7 | `ChunkShuffle` mischt zusammenhängende Blöcke. In einem nach Generationen geordneten Pool sind aufeinanderfolgende Batches dadurch gleichartig. | `n6_stream_data.py` | Beobachtung; Wirkung ungemessen |
| A8 | Resume zählt doppelte Val-Zeilen in `metrics.jsonl` (Abbruch zwischen Log und Checkpoint) im Overfit-Monitor doppelt. | `nnue_train.py` | gering, offen |

Beim Lesen von Lader, Quantisierung und Inferenzkernen in `nnue.cpp` fiel kein Rechenfehler auf. Die NNUE-C++-Tests bestehen.

## H768

Eigene Messungen gibt es nicht; Quelle ist `analysis/h768-20261223/` auf `claude/analysis-calib-mirror-20261222`.

- Belegt: gleiche Daten und Rezept, best gegen best −3,1 [−13,1; +6,8] bei festen Knoten, 6,6 % langsamer. Kein Vorteil gezeigt, ein kleiner nicht ausgeschlossen.
- Belegt: Die 256 neuen Einheiten tragen rund 0,1 % der Bewertungsvarianz; Ausgangsgewichte RMS 1,9 gegen 13,1 Rasterschritte.
- **Hypothese:** Der kleine Startmaßstab von v2 hält sie klein. Daten, Labels oder Lernrate können ebenso die Ursache sein; nichts davon wurde einzeln variiert.

### H768-V4 (`tools/n7_h768v4_init.py`)

Paarweise Aufweitung wie v2, aber Eingangs-, Bias- und Ausgangsmaßstab aus dem Elternnetz. Die Parität zum Elternnetz ist für jeden Maßstab exakt (Test mit synthetischem Elternnetz). Braucht den AVG3-Checkpoint, der nur lokal liegt.

Abnahme: V4 und H512-Kontrolle mit identischem Rezept und Daten; nach Training Varianzanteil der neuen Einheiten messen (bleibt er nahe 0,1 %, ist die Hypothese widerlegt); dann Match bei festen Knoten und, nur bei Vorteil, Zeitkontrolle. Zweiter Seed als Rauschmaß.

## H512: nächste Schritte nach Nutzen

1. A/B der Teacher-Labels mit gemeinsamem, tief gelabeltem Validierungssatz (`tools/kaggle_h512_ab.py`).
2. Datenmenge vergrößern. Zehntausende bis wenige Hunderttausend Stellungen reichen für einen Labelvergleich über den Val-Verlust, nicht für eine Stärkeaussage (bisherige Pools: rund 51 Mio. Zeilen).
3. Unabhängigen Testsatz anlegen (F5).

## Kaggle-Aufruf

```
pip install numpy torch chess==1.11.2
python tools/kaggle_h512_ab.py --arm A=<pack_a> --arm B=<pack_b> --eval-pack <referenz_pack> \
  --holdout docs/holdout/20261223 --out /kaggle/working/ab --seeds 6 7 --device cuda --owner-approved-gpu
```

Getestet wurde der Ablauf nur auf der CPU mit synthetischen Mini-Packs, nicht auf Kaggle und nicht auf CUDA.

## Nachtrag, gleicher Tag

| Befund | Stand |
|---|---|
| A1 (BT-A3 über H512) | auf `claude/research-max-h1024-20261223` gelöst (MAX-A2-Suche, Lader/Exporter bis 1024, CTest 12/12); auf den Hauptlinien unverändert |
| A5 (F7) | behoben: unerfüllbare Abhängigkeit steht in Log und `STATUS.md`; getestet nur die Entscheidungsfunktion |
| A6 (abgelehntes Netz) | `tools/sprt.py` bricht vor dem Match ab und lehnt Resume mit anderer Konfiguration ab (F2); die Engine selbst meldet weiter nur `info string` |
| A8 (doppelte Val-Zeile) | behoben, mit Test |
| neu: zwei veraltete Tests der MAX-Linie | `bench 5` erwartete 34018 statt 34256 (auch ohne Änderung); `test_futility_check` kompilierte mit GCC 13 nicht; beide auf dem Research-Branch repariert |
| neu: AVX2-Zeilenkern langsam | gekachelt, bitgleich; H512, 32 Zeilen: rund 644 → 285 ns. Gesamtwirkung in der Suche noch nicht gemessen |

### Priorität nach Wirkung

| Rang | Punkt | Spielstärke | Trainingsqualität | Tempo |
|---|---|---|---|---|
| 1 | Mehr und besser gelabelte Daten, gemeinsamer unabhängiger Validierungssatz (A4) | hoch (erwartet, ungemessen) | hoch | keine |
| 2 | Messsicherheit: abgelehntes Netz, falsches Resume (A6/F2) | verhindert falsche Entscheidungen | keine | keine |
| 3 | Virtuelle Features über dem Clip (A2/F6) | nur bei virtuellem Training | mittel | keine |
| 4 | Batch-Mischung über Generationen (A7) | unbekannt | unbekannt | keine |
| 5 | Zeilenkern (neu) | klein (erwartet, ungemessen) | keine | Kern 2,3-fach, gesamt offen |
| 6 | H768/H1024 (A1, V4) | unbekannt; v2 ohne gezeigten Vorteil | keine | H768-Kerne rund 1,5-mal so teuer wie H512 |
| 7 | A3, A5, A8 | keine | gering | keine |

## Nachtrag 2: Messungen in der Cloud (alles technisch, keine Stärkeaussage)

- **Neuer Befund A9, behoben:** `nnue_data.py generate` hatte als Standard `--sample-every 4`; dann steht in jeder Zeile dieselbe Seite am Zug (schon in `docs/V0.5/N1-RESULTS.md` notiert). Standard jetzt 5. Die neueren Pipelines übergeben 1 oder 3 und waren nicht betroffen.
- **A/B-Probelauf** (31 135 Trainingszeilen je Arm, 2 782 Val.-Zeilen mit 100k-Knoten-Label, klassischer Lehrer, nur Weiß am Zug, 10 Epochen): Val-Verlust 1000 Knoten 0,01836 / 0,01898, 16000 Knoten 0,01846 / 0,01940 (Seed 6 / 7). Kein Unterschied erkennbar; die Seed-Streuung ist größer als der Armunterschied. Der Lauf belegt nur, dass der Ablauf mit echten Daten funktioniert.
- **H768-V4-Weg:** Aufweitung des eben trainierten H512-Netzes, Training, Export; MAX-Research-Engine lädt das Netz, Bewertung auf 5 Stellungen identisch zu Python (13, 83, 41, 81, −4).
- **Tempo (Korrektur zu Rang 5):** Bei H512 mit 1,5 Mio. Knoten sind Knotenzahl und Züge identisch zur Basis. Median kNPS in 9 Durchgängen: Basis 1311, nur breit 1224, breit + gekachelt 1231 (Streuung je rund ±15 %). Der schnellere Kern bringt **in der Suche nichts Messbares**. Ob die Breitenerweiterung einige Prozent kostet, ist auf dieser Maschine nicht entscheidbar und vor Matches nachzumessen.
