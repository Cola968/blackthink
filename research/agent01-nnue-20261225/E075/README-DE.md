# E075 – echtes matched Same-Bucket Rank-QAT Training, RESEARCH ONLY

Vier echte A2 H512 QAT-Läufe auf dem isoliert freigegebenen E070-80k-Pack, Seed79/83 × Rank0/Rank.25 (368 Schritte je Lauf, 47.104 Exposures, 16 Epochen, CPU1). 4/4 exportierte BNNs Q3 <=1,1cp und 16/16 originale Engineparität. Keine Elo-Behauptung.

Die vorregistrierte Match-Hürde scheitert in beiden Seeds: tatsächliche Funktionsänderung 407/496 und 402/496, jeweils über 2cp mittlere Abweichung zur gematchten Kontrolle. Pair-Sign zur Kontrolle nur +0,0122/-0,0305 Prozentpunkte, zur Gen13 -0,8237/-0,8664. Zweiter Seed Pair-MSE geringfügig schlechter. Nicht weiter skalieren, kein Match; die 493 Referenzen sind eine korrelierte Dev-Stichprobe, keine unabhängige Elo-Schätzung. Alle w1-Integergewichte unverändert.

Portable Dateien sind verlustfreie XOR-GZIP-Deltas gegenüber exakt originaler Gen13 BNN. Lokale Rekonstruktion aus den geteilten Chunks wurde SHA-256-genau getestet. restore.py --gen13 <Gen13.bnn> --out <new-directory>. Keine Rohtrainingsdaten übertragen. Vollständige Checkpoints incl optimizer werden separat lokal mit tatsächlichem Extraktionstest im Vollarchiv bewahrt.

Nicht für Produktion oder Champion freigegeben; keine globale historische Datenfreigabe.
