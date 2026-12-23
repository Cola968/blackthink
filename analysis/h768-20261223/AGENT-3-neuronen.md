# H768: Wirkung der 256 zusätzlichen Neuronen (Diagnose, keine Spielstärke-Aussage)

## Aufbau
- Netze: `gen2-run/n7/h768v2/h768v2-best.bnn` und `h512-control-best.bnn` (gleiches Elternnetz, gleiche Daten, Seed, Einstellungen). Checkpoint-Quantisierung = BNN bitgenau; Integer-Nachrechnung gegen Exportreferenz 0/500 Abweichungen (vor Kappung/Trunkierung je Unit zerlegt).
- 20.000 Stellungen: gleichmäßig aus `gen2-run/pack-auto-16-train-p4/p0-validation.btd` (1.259.059 Zeilen). Label = gespeicherter Suchscore; MSE = Fehler von sigmoid(cp/400) dagegen.
- "Alt" = Units 0–511 (vom Elternnetz geerbt), "neu" = 512–767 (gepaarte Erweiterung). CPU, 1 Thread, ca. 65 s Rechenzeit.
- Skripte/Logs: `gen2-run/n7/agents/h768/` (`measure.py`, `measure.log`, `extra.py`, `extra.log`).

## 1. Aktivierungen (gemessen; Integer-Pfad, beide Perspektiven)
| Gruppe | Anteil aktiv (p5/p50/p95) | Mittel geklemmt | Mittel quadriert | Anteil gesättigt |
|---|---|---|---|---|
| H768 alt | 0,39 (0,07/0,36/0,77) | 0,094 | 0,0345 | 5e-4 |
| H768 neu | 0,49 (0,41/0,48/0,59) | 0,082 | 0,0206 | 2e-6 |
| H512 | 0,39 (0,07/0,36/0,76) | 0,094 | 0,0345 | 5e-4 |

- Keine tote Unit (nie aktiv oder <0,1 %). Aktive Units je Perspektive: alt 202, neu 126.
- Streuung: Gesamtvarianz der Aktivierungen alt 3,56, neu 0,50. Effektive Dimension (Participation Ratio): alt 92,7, neu 79,9, alle 768 zusammen 108,6 (H512: 93,3).
- Korrelationen: beste Korrelation neu→alt im Median 0,14 (keine >0,5). Paarpartner im Median 0,68 (p5–p95: 0,64–0,75); keine Dublette >0,9.
- Alte Unit i in H768 gegen Unit i in H512: Median-Korrelation 0,999. Abstand der alten Eingangsgewichte zum Elternnetz gleich groß (RMS 0,0270 / 0,0270).
- Verlauf (vorhandene `check-epoch*.json`): quadriertes Mittel neu 0,077 (E1) → 0,021 (E5) → 0,020 (E20); alt 0,035 → 0,033.

Deutung: Die neuen Units sind gleichförmig, schwach und häufig aktiv. Ihre Biases (47–59 von 255; Start 64) erklären vermutlich einen Teil der hohen Aktivquote. Sie kopieren die alten nicht, fügen aber wenig Varianz hinzu.

## 2. Beitrag zur Ausgabe (gemessen)
| | Summenbeitrag Std (cp) | Summe abs(Beitrag) je Stellung (cp) | abs je Unit (cp) |
|---|---|---|---|
| H768 alt (512) | 382,5 | 1404 | 2,74 |
| H768 neu (256) | 9,7 | 101 | 0,40 |
| H512 | 382,6 | 1405 | 2,74 |

- Anteil der neuen an der Eval-Varianz (Kovarianzanteil): 0,1 %; Korrelation alter/neuer Teil -0,005.
- Paare: Ausgangsgewichte zu 75 % gegensinnig, 6 % gleichsinnig (Rest mit Null). Je Paar brutto 0,79 cp, netto 0,34 cp: gut die Hälfte hebt sich auf.

Ablation ohne Nachtraining ("Mittel" = Beitrag durch Bucket-Mittelwert ersetzt):
| Entfernt | mittl. abs Änderung (cp) | p99 | MSE | Vorzeichenwechsel (bei abs>30) |
|---|---|---|---|---|
| nichts (H768) | 0 | 0 | 0,003246 | 0 |
| 256 neue, auf 0 | 7,6 | 30 | 0,003270 | 0 % |
| 256 neue, Mittel | 6,7 | 27 | 0,003264 | 0 % |
| 256 zufällige alte, Mittel (20 Ziehungen) | 156,5 | 542 | 0,013059 | 9,3 % |
| dasselbe in H512 | 154,6 | 538 | 0,012819 | 9,1 % |

Deutung: Die Bewertung wird fast vollständig von den alten Units getragen; die neuen sind eine kleine Korrektur. Die Ablation alter Units zerstört eine eingespielte Struktur und misst nicht, was ein Nachtraining ersetzen könnte.

## 3. H768 gegen H512 nach Phase und Material (gemessen)
Gesamt: mittl. abs Differenz 7,7 cp (Median 6, p95 20), Korrelation 0,9997. Zum Vergleich Abstand zum Elternnetz: H768 20,4, H512 19,9 cp.
MSE: Eltern 0,003320, H512 0,003252, H768 0,003246 (-0,2 %). Betrag der Eval praktisch gleich (+0,1 cp).

| Gruppe | n | Diff (cp) | Diff / mittl. abs Eval | MSE H768 vs H512 | neuer Anteil Std (cp) |
|---|---|---|---|---|---|
| NPM-Bucket 0 (wenig Material) | 1243 | 7,2 | 2,0 % | -0,1 % | 7,7 |
| Bucket 1 | 3199 | 6,9 | 1,7 % | -0,5 % | 8,3 |
| Bucket 2 | 3023 | 8,8 | 2,5 % | +0,5 % | 10,0 |
| Bucket 3 | 1643 | 10,3 | 2,9 % | -0,4 % | 12,7 |
| Bucket 4 | 1771 | 9,2 | 3,4 % | -0,7 % | 10,9 |
| Bucket 5 | 1532 | 8,9 | 3,1 % | +1,1 % | 10,3 |
| Bucket 6 | 1629 | 8,8 | 3,2 % | -1,3 % | 8,7 |
| Bucket 7 (volles Material) | 5960 | 6,0 | 3,8 % | -0,4 % | 6,2 |
| Damen vorhanden / keine | 10780/9220 | 7,5 / 8,0 | 3,2 / 2,3 % | -0,3 / -0,1 % | 9,5 / 9,5 |
| reines Bauernendspiel | 113 | 6,2 | 1,9 % | -1,1 % | 7,5 |
| reines Turmendspiel | 1491 | 6,9 | 2,1 % | -1,1 % | 8,6 |
| Material gleich | 7067 | 7,0 | 6,2 % | -0,2 % | 8,8 |
| Materialdiff. 1–2 / >=3 | 9924/3009 | 8,2 / 8,0 | 2,7 / 1,2 % | -0,0 / -0,6 % | 10,1 / 9,9 |
| Label abs <100 / >=400 | 5688/6001 | 7,0 / 8,4 | 10,3 / 1,4 % | -0,3 / -0,2 % | 8,8 / 10,2 |

- Korrelation (H768−H512) mit dem zentrierten neuen Anteil: 0,52. Ohne neuen Anteil (Mittel-Ablation) sinkt die Differenz nur von 7,74 auf 7,26 cp, MSE steigt auf 0,003264 (schlechter als H512).

Deutung: Die Differenz zu H512 stammt nur teilweise aus den neuen Units; der Rest aus abweichend trainierten alten Gewichten. Kein Phasen- oder Materialbereich sticht klar heraus (etwas mehr im Mittelspiel). MSE-Unterschiede je Gruppe sind klein, wechseln das Vorzeichen und haben keine Fehlerschätzung; ein zweiter Seed als Rauschreferenz fehlt. Die "best"-Checkpoints wurden auf der Validierung gewählt.

## 4. Float gegen quantisiert (gemessen, cp)
| Vergleich (mittl. abs) | H768 | H512 |
|---|---|---|
| reines Float vs. Integer | 6,88 (p99 24,5; max 40; Bias +2,1) | 6,62 (p99 23,8; max 46; Bias +0,5) |
| Gitter-Float vs. reines Float (Gewichtsrundung) | 6,98 | 6,70 |
| Integer vs. Gitter-Float (Endtrunkierung) | 0,50 (max 1,0) | 0,50 (max 1,0) |
| nur Ausgangsgewichte (w1) gerundet | 6,54 | 6,18 |
| nur Eingangsgewichte (w0) gerundet | 2,52 | 2,60 |
| nur b0 / nur b1 gerundet | 0,51 / 0,00 | 0,50 / – |

- H768, nur eine Gruppe gerundet: alte Units 6,72; neue 1,71; zum Vergleich 256 alte (0–255) 4,78.
- MSE H768: reines Float 0,003251, Integer 0,003246.
- Je Bucket 5,8–8,6 cp, in beiden Netzen ähnlich (Maximum Bucket 3).

Deutung: Hauptquelle ist die Rundung der Ausgangsgewichte (Raster 1/64). Die neuen Units tragen wenig dazu bei; relativ zu ihrem Beitrag (Std 9,7 cp) ist ihr 1,7-cp-Effekt aber grob. Beide Netze sind mit QAT trainiert: Das Training sah das Gitter, deshalb ist "reines Float" kein Qualitätsziel, und der Abstand ist kein Verlust (MSE wird nicht schlechter).

## 5. Gewichtsbereiche und Clipping (gemessen, Integer-Gitter)
| | w0 RMS / max | w1 RMS / max | w1 >=126 | w1 = 0 | Akkumulator beobachtet | Lader-Schranke |
|---|---|---|---|---|---|---|
| H768 alt | 40,0 / 347 | 13,1 / 127 | 3 | 0,6 % | -1820 … 552 | 13886 |
| H768 neu | 13,7 / 71 | 1,9 / 7 | 0 | 10 % | -396 … 310 | 2891 |
| H512 | 40,0 / 347 | 13,1 / 127 | 3 | 0,6 % | -1822 … 557 | 13885 |

- Trainingsclip (abs 1,98): w0 nirgends erreicht; bei w1 je ein Float-Gewicht in den alten Units (H768 und H512), keines in den neuen.
- int16-Grenze 32767 weit entfernt. Größtes w1 je Bucket identisch in beiden Netzen (Buckets 2–4 erreichen 127).

Deutung: Clipping ist kein Thema der neuen Neuronen. Sie nutzen nur 7 von 127 Ausgangsstufen.

## Fazit und Grenzen
- Gemessen: Die 256 neuen Units sind aktiv und nicht dupliziert, ändern die Bewertung aber nur um etwa 7 cp im Mittel; H768 und H512 sind auf diesen Stellungen nahezu gleich.
- Vermutung (nicht geprüft): Das Elternnetz erklärt die Ziele schon weitgehend, und die bei ±1/64 (eine Rasterstufe) startenden Ausgangsgewichte wachsen bei lr 2e-4 in 20 Epochen nur wenig. Ob längeres Training, eigene Lernrate oder ein Start von Grund auf das ändert, wurde nicht gemessen.
- Nicht enthalten: Spielstärke, Geschwindigkeitskosten, unabhängige Testdaten außerhalb dieser Selbstspielverteilung, Seed-Streuung.
