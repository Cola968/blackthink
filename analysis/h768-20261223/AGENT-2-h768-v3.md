# H768 v3: Entwurf (Stand 23.12.2026, ca. 09:40)

Nur Entwurf. Nichts ausgeführt, kein GPU-Code. **GPU ist gesperrt** (`gen2-run\auto\GPU_SAFETY_PAUSE.json`, nur der Besitzer hebt das auf). Grenzen: 900 MHz, 100 W.

## 1. Ausgangslage (vorhandene Messungen und Protokolle)
| Befund | Wert | Quelle (unter `gen2-run`) |
|---|---|---|
| Val-Minimum H768 / H512 | Ep. 5: 0,0030634 / 0,0030676 (−0,14 %, je 1 Seed) | `n7\h768v2\h768`, `n7\h768\h512-control` |
| Val Ep. 20 gegen Bestwert | H768 +1,4 %, H512 +0,8 % | `metrics.jsonl` |
| Lernrate bei Ep. 5 (Cosinus) | noch ca. 1,7e-4 | Formel `lr_at` |
| Fixed 25k, **final gegen final**, 1.000 Paare | −6,8 [−17,0; +3,4] | `pipeline\h768v2-vs-h512-fixed` |
| Zeitkontrolle dazu | nicht gelaufen (Bedingung Untergrenze > −10 verfehlt) | `pipeline\pipeline.log` |
| Neue Neuronen v2 | tot/doppelt 0 %; Aktivierung 0,077 (Ep. 1) → 0,020 (Ep. 20), alte ca. 0,033 | `check-epoch*.json` |
| NPS H768 v2 | nicht gültig gemessen (v1: −5,9 / −10,3 %) | Roadmap |

Folgerung: Für das finale Netz ist kein Vorteil von H768 gezeigt (das Intervall schließt auch keinen kleinen aus). Best gegen best läuft seit 09:38 (`n7\h768-priority`); **dieses Ergebnis steuert v3**.

## 2. Tor G0: vor jeder GPU-Minute (Ergebnis der laufenden Kette lesen)
| best768 gegen best512 (fixed 25k) | Folge für v3 |
|---|---|
| Punkt > 0 | Matrix aus Abschnitt 5 vollständig |
| Punkt ≤ 0, Obergrenze ≥ 0 | nur H512-Arme (Rezept nützt auch H512); H768 wartet auf bessere Labels/Daten |
| Obergrenze < 0 | H768-Rezeptarbeit stoppen; zuerst Labels/Daten |

Die Vergleiche best gegen final (beide Breiten, je 600 Paare) derselben Kette legen die Checkpoint-Regel fest (Abschnitt 4).

## 3. Rezept
**Lernrate und Zeitplan.** Das späte Ansteigen des Val-Verlusts spricht für einen kürzeren Zyklus (Hypothese, kein Stärkebeleg). „Bei Ep. 5 abbrechen“ und „6 Epochen mit vollem Cosinus“ sind verschiedene Rezepte; getestet wird das zweite (`--epochs 6`), zusätzlich mit halber Lernrate. Warm-up: zurückgestellt, kein Befund dafür.

**Initialisierung der 256 neuen Neuronen.** Gepaarte Aufweitung v2 beibehalten (Eingangsgewichte je Paar gleich, std 0,05; Bias 0,25; Ausgang ±1/64): paritätsgleich zum Elternnetz und ohne tote Neuronen. Start wie v2: `n7\h768v2\init\checkpoint.pt` (sha256 `c6beff45…`), H512 aus `avg3.pt` (`6848393f…`). So bleibt der Vergleich mit v2 gültig.
- **Nie `--widen-init` benutzen:** im Trainer steckt noch die v1-Aufweitung (Ausgang 0), die unter QAT tote Neuronen erzeugt hat.
- Fortsetzen ab `h768v2\best.pt` auf denselben Daten: nicht empfohlen (mehr Training auf demselben Pool). Erst mit neuen Daten sinnvoll, dann H512 ebenso ab seinem `best.pt`.
- Vor jeder Änderung der Init: CPU-Ablation (neue Neuronen nullen, Beitrag zur Bewertung messen). Skript fehlt; erst nach der Messkette.

**Regularisierung.** `--weight-decay 0.05` als eigener Arm. AdamW wirkt entkoppelt auf alle vier Tensoren (auch Biases) und auf selten gesehene Merkmalszeilen; rechnerisch ca. 10 % Schrumpfung über 6 Epochen. CLIP ±1,98 bleibt. Datenseitige Maßnahmen (weniger verwandte Stellungen, mehr Daten) und WDL-Anteil λ>0 sind eigene Experimente, nicht Teil dieser Matrix.

**Early Stopping.** Für die 6-Epochen-Arme keines. Für spätere lange Läufe `--early-stop-patience 3 --min-delta 0.001` (rechnerisch Stopp nach Ep. 8, Bestwert Ep. 5 bliebe erhalten). Spart Zeit, ändert bei gleichem Zeitplan das beste Netz nicht. Optional `--lr-plateau-patience 2`.

## 4. Checkpoint-Wahl (vor dem Training festlegen, für beide Breiten gleich)
1. Jede Epoche speichern (`--save-every-epoch`, `--save-best`).
2. Standardkandidat: `best.pt`, außer die laufende Kette zeigt für beide Breiten „final besser“ (Punktwert); bei Widerspruch bleibt `best.pt`.
3. Mittel der Epochen best−1 bis best+1 nur beim Siegerrezept als Zusatzkandidat, auf eigenen Eröffnungen gegen `best.pt` gesichtet. Anhaltspunkt aus einem anderen Lauf: AVG3 +26,7 [8; 45] gegen best ±0 [−19; 19] (andere Referenz-Konstellation, nicht übertragbar).
4. BEST und FINAL immer berichten.

## 5. Experimentmatrix (jede Zeile H768 **und** H512)
Gemeinsam: Pack `pack-auto-16-train-p4`, Batch 16.384, λ=0, QAT, BT-A3, Bucket-Schema 1, Seed 6, ein Engine-Binary.
| Arm | Änderung | Zweck |
|---|---|---|
| K0 | vorhandene Läufe v2 / Kontrolle (20 Ep., lr 2e-4, Ende 10 %) | Referenz, keine GPU |
| K1 | `--epochs 6` | kurzer Cosinus |
| K2 | wie K1, `--lr 1e-4` | Lernrate (gegen K1) |
| K3 | wie K1, `--weight-decay 0.05` | Regularisierung (gegen K1) |
| K*-S7 | Siegerarm mit `--seed 7` (nur Datenreihenfolge; gleiche Init) | Wiederholung |

Plateau- und Warm-up-Arme sind bewusst nicht dabei (weniger Vergleiche, weniger Zufallssieger).

## 6. Abnahmeregeln (Val-Verlust allein entscheidet nichts)
**A0 Technik, je Netz:** `n7_arch_check`-Gate bei Init (Parität 0 Abweichungen) und nach Ep. 1, 3, 6; Export: Engine = Python, Gitterabweichung ≤ 1,1 cp, float gegen quantisiert im Mittel ≤ 15 cp; Netz-Hashes beider Seiten notieren.
**A1 Sichtung:** Kk gegen K0 derselben Breite, fixed 25k, 600 Paare, neue gepaarte Eröffnungen (Farbtausch), für alle Arme dieselben. Siegerrezept = höchste Summe der Punktwerte beider Breiten, Summe > 0, keine Breite mit Obergrenze < 0. Sonst bleibt K0. Ein Rezept für beide Breiten.
**Grenze der Sichtung:** 600 Paare ergeben ca. ±13 Elo (abgeleitet aus ±10 bei 1.000); kleine Unterschiede sind damit nicht trennbar.
**A2 H768 gegen H512** (Siegerrezept, wieder neue Eröffnungen): fixed 25k 1.000 Paare → NPS (A/A plus abwechselnde Paare, exklusiv) → TC 10+0,1 SPRT [0,+5], nur wenn fixed-Untergrenze > −10. H768 wird nur Hauptbreite bei **bestandenem TC-SPRT** und fixed-Punkt > 0 im Seed-7-Paar (1.000 Paare). Unentschieden = keine Übernahme.
- Vorschlag (Besitzerentscheidung): Deckel 2.000 statt 600 Paare, weil 600 oft unentschieden bleibt. Deckel vor dem Start festlegen, nicht nachverlängern.

**A3 Beförderung:** eigener Test gegen den Champion; Selbstspiel-Elo nicht addieren.
**Holdout:** Eröffnungen und Partien aus `h768-priority` und allen Abnahmematches nie ins Training. Ein versiegelter Testsatz dient weder dem Training noch der Epochenwahl.

## 7. Trainer: vorhanden oder Codeänderung (geprüft in `bt-windowA2\tools\nnue_train_fast.py`)
| Vorschlag | Status |
|---|---|
| `--epochs`, `--lr`, `--lr-final-ratio`, `--weight-decay`, `--seed` | vorhanden |
| `--init-checkpoint`, `--save-best`, `--save-every-epoch`, `--checkpoint-every`, `--stop-after-steps` | vorhanden |
| `--early-stop-patience`, `--min-delta`, `--lr-plateau-patience` (`bt-nr\tools\n7_overfit.py`) | vorhanden; laut Roadmap nur auf CPU geprüft |
| Gepaarte Init (std, Bias als Argumente) | in `n7_arch_check.widen_paired`, nicht im Trainer; keine Änderung nötig |
| Warm-up, eigene LR je Neuronengruppe, Einfrieren | **Code nötig** (nur ein Cosinus, eine Parametergruppe) |
| Validierung innerhalb einer Epoche, EMA | **Code nötig** |
| Early-Stop-/Plateau-Werte in `config.json` | **fehlen dort**: Resume mit anderen Werten wird nicht abgelehnt (kleine Änderung; sonst Kommando protokollieren) |
| Epochenmittel | Trainer unverändert; `n7_avg_chain.py` ist fest verdrahtet, **neues kleines Skript** |

**Ablaufskript (Code nötig):** `n7_h768v2.py` hat lr, Epochen und Uhrzeiten fest eingebaut und startet nicht über die GPU-Wache. v3 braucht ein neues Skript, das beide Breiten samt Export und Matches verkettet, losgelöst läuft und das Training über `n7_leased.py` / `n7_gpu_guard.py` startet.

## 8. Zeiten
**GPU, gemessen** (H768 v2 und H512-Telemetrie; 51,25 Mio. Zeilen je Epoche):
- ca. 2.570 MHz, 99 W: H768 136 s/Epoche (ca. 377.000 Pos./s), H512 109 s (ca. 470.000).
- H768, Ep. 16–20 bei 990 MHz, ca. 62 W: 221 s/Epoche (ca. 232.000 Pos./s).

**Bei 900 MHz abgeleitet, nicht gemessen:** H768 221–243 s/Epoche (Obergrenze = rein taktbegrenzt), H512 177–195 s (über Verhältnis 1,25).
| Block | GPU-Zeit ohne Eingriff der Wache |
|---|---|
| 6-Epochen-Lauf H768 / H512 | 22–24 / 18–20 min |
| K1–K3, beide Breiten | 2,0–2,2 h |
| plus Seed-7-Paar | zusammen 2,7–2,9 h |
| (20 Epochen H768 zum Vergleich) | 74–81 min |

**Risiko Wache:** ab 35 % Lüfter oder 66 °C läuft der Trainer nur jede zweite Sekunde (bis ca. doppelte Zeit); über 38 % für 10 s Sicherheitsstopp bis zur Freigabe durch den Besitzer. Bei 990 MHz lag der Lüfter bei 39–40 %: das hätte den Stopp ausgelöst. Ob 900 MHz darunter bleibt, ist offen. Daher `--checkpoint-every 1000` und zuerst ein kurzer, freigegebener Lasttest.

**CPU (2 Partien parallel):**
| Block | Zeit |
|---|---|
| Fixed 25k 1.000 Paare | ca. 30 min (gemessen: 1.794 s) |
| A1: 6 × 600 Paare | ca. 1,8 h |
| A2 fixed + Seed-7-Paar | ca. 1 h |
| Export je Netz | ca. 2 min (gemessen 93–131 s) |
| TC 10+0,1, 600 / 2.000 Paare | ca. 5 / 17 h (Hochrechnung aus ca. 2 Paare/min) |

## 9. Reihenfolge
1. Messkette abwarten, G0 anwenden. 2. Ablaufskript schreiben und auf CPU mit Mini-Pack prüfen (nach der Kette). 3. Besitzer: GPU-Freigabe, Deckel für TC. 4. K1–K3 → A1 → Seed 7 → A2.
