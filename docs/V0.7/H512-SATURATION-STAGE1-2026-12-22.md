# H512-Sättigung, Stufe 1 (statische Auswertung, 22.12.)

Anhang zur Master-Roadmap (S19), kein eigener Plan. Grundlage: Auswertung durch einen Lese-Subagent; Zahlen aus `metrics.jsonl`, `sprt/*.log`, `state.json`, Nachtbericht 21.12. Stichproben nachgeprüft, nicht jede Zahl.

**Ergebnis:** Eine Sättigung von H512 ist weder belegt noch ausgeschlossen. Netzgröße, Datenmenge und Labeltiefe wurden nie isoliert verglichen.

| Netz | Rezept / Pool | bestes Val* | Elo fixed 25k (95 %) | Elo STC 3+0.03 |
|---|---|---|---|---|
| a12c0 (A2) | Warmstart, lr 2e-4 | .002966 | +37,0 [13; 61] | +14,5 [−3; 32] |
| a13c0 (A2) | 48,5 Mio | .002959 | +13,8 [3; 25] | +9,3 [−7; 25] |
| a14c0 (A2) | 56,7 Mio | .002949 | +21,0 [5; 37] | +16,2 [−1; 33] |
| a15c0 (A2) | ~51 Mio, 6 Mio neu @5k, Gen14 ausgeschlossen | .003031 | −4,5 [−20; 11] | – |
| a16c0 (A2) | ~51 Mio | .003031 | +22,7 [6; 40] | +1,7 [−16; 19] |
| Mirror AVG3 (A3) | 56,7 Mio, Mittel Ep. 18–20 | ~.00298 | +27,1 [7; 47] vs a14c0 | vs a16c0 −6,8 [−31; 16] (10+0.1) |

\* Validierung nur aus dem neuesten Pack; Generationen sind darin **nicht vergleichbar**. Elo jeweils gegen den Vorgänger; nicht addieren.

## Belegt
- Val-Loss sagt Elo nicht voraus: auf demselben Val-Set hat Mirror höheren Loss als a14c0, AVG3 ist stärker. `best.pt` wird trotzdem nach Val gewählt (Epochenrauschen ~±.00002).
- Checkpoint-Wahl wirkt stark: Seed 2 gegen Gen13 c0: best ±0 [−19; 19], AVG3 +26,7 [8; 45].
- Val flach ab Epoche 1–2 bei Warmstart; a16v2 (kleinerer Pool, mehr Epochen) divergiert (Val .00305 → .00322).
- 12 Mirror-Verlängerungsnetze (m1–m3) sind exportiert, ohne Testergebnis; AVG3 wurde für die A2-c0-Kette nie getestet.

## Unbekannt
Kapazität, nötige Datenmenge, Grenze durch Labeltiefe (RL100 vs RL25: +5,3 [−4; 14], nur 1,13 Mio Zeilen), Größe des Seed-Rauschens.

## Experimente (Reihenfolge)
1. Ein versiegeltes Mess-Set (partieweise getrennt, mehrere Generationen, tiefe Referenzlabels + Ergebnis; nie Training, keine Kalibrierungsdaten). Nutzen nur, wenn es bekannte SPRT-Ergebnisse richtig ordnet.
2. Vorhandene Netze testen (m1–m3, AVG3 von a16c0) und ein Rezept mit zweitem Seed wiederholen (Rauschmaß).
3. Label-Arm: dieselben Stellungen (~11 Mio) mit demselben Teacher 2,5k vs 10k; gleicher Start und Schritte.
4. 2×2: {H512, H768} × {~25, ~100 Mio}, nach Partien verschachtelt, gleiche Schritte und neutraler Start; fixed und TC getrennt.

H768 vor H1024; H1024 nur, wenn H768 im Zeittest trägt (H1024 bleibt eigener Untersuchungspunkt).
