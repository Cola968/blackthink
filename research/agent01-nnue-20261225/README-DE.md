# BT-AG01: positionsabhängiges NNUE-Lernziel (RESEARCH ONLY)

Run-ID `AG01-RANK-QAT-20261225T1935Z`. Original Gen13 A2 H512. Kein Training eines Projektmodells durchgeführt. Keine Engine-/Format-/V10-Gate-Änderung. Kein Elo-Beleg.

## Reale Diagnose

- E070 80k-Teacher besitzt wesentlich bessere vorhandene 200k-Dev-Referenz-Übereinstimmung als 20k. E071 vier echte 368-Step-QAT-H512-Netze übernahmen den Qualitätssprung aber nicht: alle vier `w1`-Integer-Matrizen unverändert. Float-Max-Delta blieb unter QB64-Halbschritt (.0078125); FT bewegt sich.
- Auf den bestehenden 493 frischen, nicht geschützten 200k-Dev-Referenzen: 16.390 einzigartige *ungeordnete* Paare innerhalb desselben Materialbuckets und aus verschiedenen Ursprungsspielen. 20k→80k Teacher verbessert deskriptive Pair-Sign-Übereinstimmung 92,13→94,39%, ankergewichtete Differenz-Wahrscheinlichkeits-MSE .005315→.004077.
- Tatsächliche Gen13- und E071-BNNs: ursprüngliches Gen13 79,81% Pair-Sign-Übereinstimmung; trainierte 20k 79,05/79,02%, 80k 78,97/78,97%. Gleichzeitig bessere Pair-MSE (Gen13 .034084→.03291–.03308). Das ist ausdrücklich keine unabhängige Paarstichprobe (Positionen wiederverwendet), kein Elo/Oracle. Noch ein MSE-Minimum allein ist kein Erfolg.
- Geprüfte exakte bisherige Batch-Reihenfolgen (Seed79/83, je 368×128): 47.101/47.102 von 47.104 Ankern mit mindestens einem qualifizierten Peer. Keine Resamples nötig.

## Isolierte neue Hypothese und Laufvertrag

Auxiliary loss (nur einziges neues Rezeptmerkmal):

```
L = bestehendes pointwise MSE + 0.25 * mean_i mean_j [(sigmoid((pred_i-pred_j)/400)
                                         - sigmoid((teacher_i-teacher_j)/400))^2]
```

`j` ist derselbe Materialbucket, anderer exakter uint32-Spielindex und derselbe echte Batch. Modell-Output im Trainer schon in CP/400. Einmaliger Forward; alle zulässigen Paare. Anker-Mittelung statt quadratisch bevorzugter häufiger Buckets. Singleton-Anker behalten ihr unverändertes pointwise Ziel, Zusatzterm 0. Kein Batch <95% bzw Gesamt <99% Peer-Coverage erlaubt. Relevante positionsabhängige Signalrichtung ohne additive Bucket-Offsets; Punktziel bleibt vollständig erhalten. Keine Änderung von LR, QAT QB64/QA255, Format, Datenmenge oder Tiefe.

**Nächster Lauf nur mit realer Koordinator-Lease, freiem Volume ≥1.5 GiB, exakt autorisiertem E070-gate + BNN/Pack/Init-Hashes.** Aktueller Speicher darunter, deshalb blockiert. Je Seed79/83 kontrolliert 0.0 vs 0.25 Rankgewicht, E070-80k identische 2987/496 Zeilen, originaler Gen13 exact warmstart, A2 H512, LR3e-5, AdamW, QAT, batch128, WDL0, 16ep/368 steps/47.104 exposures, CPU single-thread in beiden (E071 hatte vier Threads; alte Kontrollresultate als Kontext, nicht bit-identische matched control behaupten). Fixe letzte Checkpoints, nicht dev-optimiertes Selection. Match nur neue getrennte Panels. Gates: Q3/FID +16/16 Engineparität, Exportfunktion tatsächlich geändert ≥50/496 und mean abs ≥1cp; **beide Seeds** auf der vorhandenen nicht geschützten 493er Referenz: Pair-Sign besser als gematchte Rank0-Kontrolle und Gen13 mindestens +0,25 Prozentpunkte, Pair-MSE nicht schlechter als Kontrolle, raw 200k-MAE nicht >Gen13+2cp. Ausschließlich deskriptive Dev-Proxies und Vorbedingung; kein geschützter Test, keine wiederholte Chicken-Picking. Falls bestanden, frische disjunkte gepaarte 20k-node Panels (64 Paare/Seed separat gegen Original Gen13 und gematchte 80k Rank0, vollständige Replay-/Ausschlussquittung). Unabhängiger Zeit-Endtest nur bei konsistenter Richtung, vorregistrierte Paarzahl und berichtete Präzision, Zeitverluste zählen. 95%-Paar-KI, keine Elo-Addition, keine automatische Beförderung.

## Tatsächliche synthetische Prüfungen

`synthetic_rank_test.py`: H16 A2 QAT drei Schritte in-memory, künstliche Features, kein Projektmodell. Defaultverlust exakt gleich; Bucket-Offset-Invarianz, Bucket-Gradientensummen ≤1.9e-9, vier Negativfälle verworfen, Kandidatenparameter ändern sich, deterministische Wiederholung exakt.

`synthetic_cli_gate.py`: isolierter echter Trainer H16 vier Schritte auf bereits vorhandenem ausdrücklich synthetischem Pack. Default-Modell/Optimizer/Config/Step vollständig exakt gegenüber Originaltrainer; Kandidat 2→4 Resume vs 4 uninterrupted exakt; ungated Projektpack und Projektpack unter Synthetic-Flag beide vor Ausgabe abgelehnt. Projektlauf nur durch externen aktuellen Koordinator-Receipt mit Run-/Machine-Lease-ID; keine Selbstfreigabe. Alte Gates unverändert; echte synthetische Ausführung ist keine Freigabe des Projekts.

Code-Generierung pinnt ursprünglichen Trainer SHA `9124618d4aef50fb2e74b1912df9ebd114775e4d8b9f0b0c3e5777fe6c6e9505`. Reproduzierbar: `python make_rank_trainer.py`, den bestehenden Torch/Trainer-PYTHONPATH verwenden; anschließend jeweilige Prüfskripte ausführen. Kein neuer Download. Private Artefakte nur Code/aggregierte Ergebnisse; keine BTDATA-, PGN- oder Modellbytes übertragen.

### Reales Gradientensignal (read-only)

Ein zusätzlicher diagnostischer Lauf berechnet an den exakten quantisierten Gen13-Outputs der geplanten ersten 23 Batches beider Seeds **nur die Gradienten bezüglich skalarer Logits** (keine Modellparameter, kein Optimizer, kein Training). Median Norm-Ratio des 0,25-Rankterms zum Punktterm 0,410 (0,370–0,481); Median Gradientenkosinus 0,885 (0,789–0,940), maximale Bucket-Gradientensumme des Rankterms 3,25e-19. Das Signal ist also moderat und nicht überwiegend orthogonal, mathematisch aber frei von additiven Bucket-Gradientsummen. Keine Behauptung, dass dies Stärke erhöht. Details `GRADIENT-SIGNAL.json`.
