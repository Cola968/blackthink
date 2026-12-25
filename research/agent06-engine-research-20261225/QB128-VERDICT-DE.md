# DOT-AG06-QB128-VIRTUAL-EVAL-R2 (25.12.2026)
**STOP: QB128-Training/Engine-Implementierung gegenwärtig nicht freigeben.**
4 exakt gepinnte E071-Checkpoints (79/83 × 20k/80k), 496 identische E070-Dev-Stellungen, davon 493 mit vorhandenem korreliertem eigenem Gen13-200k-Referenzscore. Kein neues Netz, keine Partien/Labels, keine neue Suche, kein Training. Eigener int64 NumPy-Inferenzkern mit vorhandener Blackthink-Featuredekodierung. Alle 4 vollständigen Q64-Parameterfelder je Checkpoint exakt identisch zum existierenden BNN; integer Vorhersagen gegen vorhandenen Referenzkern 496/496 pro Netz einschließlich Gen13; neutrale x2-Ausgangsgewichte & Bias mit QB128 ergeben dieselben Integerwerte 496/496 pro Netz. Alle 4 200k-Fehlermetriken reproduzieren bestehendes E071-Resultat exakt. Beide E070-Packs Bytegleichheit außerhalb der Scorefelder und Scoreclip ±1000 validiert; auch rohe Labels ausgewertet. Paarvergleiche nur innerhalb Materialbucket, unterschiedliche Spiele, 16.390 ungeordnete Paare auf 493 gemeinsam referenzierten Dev-Zeilen, deskriptiv, keine unabhängigen Konfidenzintervalle.

| Seed / Arm | Geänderte / 496 | Ø QB128-QB64 cp | Anteil Bucket-Mittel am quadratischen Effekt | Δ raw MAE (200k) | Δ centered MAE | Δ Rank Sign pp |
|---|---:|---:|---:|---:|---:|---:|
|79 / 20k|313|+7.18|91.15%|-0.781|-0.209|+0.0122|
|79 / 80k|351|+9.97|92.94%|-1.000|-0.273|-0.0305|
|83 / 20k|350|+6.30|88.58%|-0.783|-0.119|+0.0610|
|83 / 80k|361|+7.84|90.91%|-0.866|-0.078|+0.0183|

Alle veränderten Integer-Ausgaben ausschließlich positiv, kein negativer Fall. Bias-Rundung allein 0/496 geänderte cp bei allen vier (Q128-w1 bei ansonsten x2-Bias). Der neue Effekt ist überwiegend systematischer Offset aus w1. Gen13 raw MAE 237.56 und bucket-centered MAE 258.82, Rangvorzeichenagreement 79.81%, Ziel ist kein echter Wahrheitswert. Zentrierung wird am selben Dev-Satz vorgenommen und diagnostiziert nur. Innerhalb-Bucket Rang-Sign-Metrik praktisch unverändert und nicht konsistent; sigmoid-Differenz-MSE verbessert sich sehr gering. Keine Elo-Behauptung.

80k gegenüber exakt gepaartem 20k-Modell bleibt bei QB128 in beiden Seeds schlechter auf derselben 200k-Referenz: raw MAE +0.325/+0.511cp, centered +0.016/+0.206cp, rank sign -0.1220/-0.0915 Prozentpunkte (Seed79/83). QB64 entsprechender raw +0.544/+0.594, centered +0.080/+0.165. QB128 löst das tiefere-Teacher-Problem also nicht. Keine Elo-Matches oder neue QB256-Experimente aufgrund dieses Signals.

Erst neuer Ansatz zur positionsspezifischen Lerninformation (z.B. AG01 same-bucket cross-game rank separat oder AG05/06 matched sibling labels nach eigenem Gate) rechtfertigt neue Evaluation. Q128-Format-Spezifikation und C++-Bounds aus Welle 1 bleiben technische Forschung, ohne Integration.
Reproduktion mit bestehendem Torch-PYTHONPATH, 1 Thread, `PYTHONDONTWRITEBYTECODE=1 python day25-expansion/agent06-research/qb_virtual_inference.py`. JSON enthält gepinnte Eingaben, aggregierte Metriken und Bucket-Streuung; keine Rohdaten/Netzgewichte.
