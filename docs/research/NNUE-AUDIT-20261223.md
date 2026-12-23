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
