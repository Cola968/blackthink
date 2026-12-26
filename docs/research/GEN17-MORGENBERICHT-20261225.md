# GEN17 Independent – Morgenbericht 25.12. (Teil Claude, Stand 05:20 MEZ)

**Ergebnis: Kein Kandidat ist nachweislich stärker als Gen13. Keine Champion-Änderung.** Alle Netze RESEARCH_ONLY.

## 1. Trainingsstellungen (IMPLEMENTED, VERIFIED)
- Eigener Lehrer Gen13, 20.000 Knoten: 2.556.279 eindeutige Stellungen (3.721 Matt/ohne Wert verworfen). Zusätzlich 499.801 mit 5.000 Knoten, 470.914 ruhige (aus 500k).
- Pool nach Holdout-Ausschluss und Deduplizierung: 8.559.812. Keine Stockfish-Labels im Training.
- Schwarz am Zug 49,7 %; 25–32 / 13–24 / 2–12 Steine: 35 / 39 / 27 %; |cp|>500: 40 %; |cp|<100: 20 %.

## 2. Datenqualität und Ausschlüsse
- Ausschluss: eingefrorene Holdout-Digests (Tier A/B). 8 lokale Holdouts fehlen: Abdeckung PARTIAL.
- Fehler gefunden: Partien mit nur reklamierbarem Remis (threefold-next, 50claim; 26,5 % des Pools) haben unzuverlässige Ergebnisse. Für den Ergebnis-Arm maskiert (tools/gen17/mask_claims.py). Die Selfplay-Regel selbst ist unverändert.
- Lehrertiefe gegen 200k (1.986 Stellungen, MSE): statisch 0,0074; 5k 0,0019; 20k 0,0010; 50k 0,0006.
- Rams 10k-Paket geprüft (Quarantäne, nicht trainiert).

## 3. Trainingsläufe (50 Läufe, 2 Seeds je Arm, Warmstart Gen13)
Rezepte: tools/gen17/elite-{a,b,q,b1000,h,f,b2500}.json. Partien: 13811 gepaarte Eröffnungen (Paare), 5.000 Knoten.

## 4./5. Elo gegen unverändertes Gen13 (SCREEN, 95-%-Intervalle, nicht bestätigt; viele Kandidaten = Auswahlverzerrung)
| Arm | Elo |
|---|---|
| 100k, lr 5e-5 | +5 [-12, +22] |
| 100k, lr 2e-4 | -50 [-68, -33] |
| 500k, lr 5e-5, 4M Visits | -25 [-42, -9] |
| 500k, lr 3e-5 / 2e-5 / 1e-5, 4M Visits | +5 [-12,+21] / -1 [-18,+16] / -10 [-26,+7] |
| 500k Warmup / Ergebnis 0,2 / 5k-Labels | -17 / -15 / -24 |
| 500k Epoche 1 / 2 / 4, EMA | -5 / +2 / -17 / -3 |
| 500k AVG3 / AVG5 | -21 / -24 |
| Start N7-A (gegen N7-A) | -22 [-39, -4] |
| 500k kurz (1M Visits, 3e-5) | +3 [-8, +15] |
| 500k nur ruhige Stellungen | +5 [-8, +16] (gegen ungefiltert +7 [-4, +18]) |
| 1M | -0 [-12, +12] |
| schwierige Mischung gegen gleich teure Kontrolle | +4 [-8, +16] |
| 3–4-Steine-Tablebase dazu (gegen Kontrolle) | +3 [-9, +15] |
| 2,5M | +8 [-5, +20] |
- N7-A gegen Gen13, 800 Partien 4+0,04: -10 [-24, +4].
- Folgerung: langes Feintuning entfernt das Netz von Gen13 und schwächt es; kurze Pläne verhindern das. Mehr Gen13-20k-Daten allein brachten bisher keinen belegten Gewinn.
- Bestätigungslauf: nicht gestartet (kein Intervall über null).

## 6. Geschwindigkeit (VERIFIED Knotenidentität; NPS vorläufig, unter Last)
- PGO+LTO: MAX-A2 +11,9 %, x86-64-v3 +10,2 %; MAX-B x86-64-v3 +9,8 % (je gegen eigenen Normalbuild).
- MAX-B technisch geprüft (CTest 12/12, Akkumulator-Parität, identische Suche). Stärke: INCONCLUSIVE (siehe Nachtrag).

## 7. Behobene Fehler
Ergebnis-Maskierung bei reklamierbarem Remis; Daten-Audit-Schwelle für Suchlabels (dokumentiert ausgenommen); Sicherung abgeleiteter Netze (EMA/Epoche/Mittel).

## 8. Ressourcen
4 CPU-Kerne im Container, keine GPU, 0 Euro. Kaggle nutzt nur Ram.

## 9. Branches und Artefakte (privat)
- claude/research-nnue-20261223 (Werkzeuge, Rezepte, dieser Bericht)
- claude/research-nets-20261224 (alle GEN17-Inferenznetze; volle Optimizer-Stände nur für b500-lr3e5)
- claude/max-b-20261224, claude/data-pool-20261224
- Die Labeldateien liegen nur im Container (reproduzierbar mit own_label.py).

## Nachtrag 08:05 MEZ: externe Kalibrierung Gen13 (VERIFIED als Messung, kein offizielles Rating)
- MAX-A2-Profil mit Gen13, 10+0,1, 1 Thread, 64 MB: **3383 [95 % 3361 .. 3408]**, 600 Partien gegen Drofa 4.1.0, Cadie 2.1, Stash 33.0 (Referenzwerte dieser Engines). Gegen Stash 37.0 (stärker): 3402 [3360 .. 3443], 200 Partien. 0 Zeitüberschreitungen.
- Die Unsicherheit der Referenzwerte selbst steckt nicht im Intervall. Kein CCRL-Anspruch.
- Zum Vergleich: das klassisch gelabelte Forschungsnetz n8000-e8 erreichte unter gleichem Aufbau 2808.
- MAX-B-Zeittest: erster Versuch nicht gelaufen (Fehler im Eröffnungsgenerator, behoben), Ergebnis (09:00 MEZ): **MAX-B gegen MAX-A2, beide PGO+LTO, 4+0,04, 1.200 Partien: -0,6 [-11,4, +10,2]**. Kein belegter Spielstärkegewinn; MAX-B wird nicht übernommen.

## Läuft / geplant
- Alle Testketten beendet.
- DONE: Pfad-Digests der Match-Partien in docs/holdout/20261225-paths.

## 10. Empfehlung für die nächsten vier Tage
1. Lehrer verbessern statt nur mehr Zeilen: tiefere Labels (80k–160k) auf 250k–500k, gegen 20k bei gleichem Rechenaufwand.
2. Trainingsziel prüfen: echte Ergebnisse aus Rams realized-only-Partien mit kleinem Gewicht (nach bestandenem Gate).
3. Prüfen, warum Feintuning driftet (Zielskala, Verlust, Quantisierung) bevor weiter skaliert wird.
4. PGO+LTO-Build und MAX-B erst nach Zeitkontroll-Nachweis und deiner Zustimmung übernehmen.
5. GEN18 erst, wenn ein GEN17 bestätigt besser ist.

## Nachtrag 12:20 MEZ: Labeltiefe
- Screen (5.000 Knoten): deep80 gegen Gen13 +16,1 [+4,6, +27,6]; gegen deep20 +4,2 [-7,3, +15,7].
- Vorab festgelegte Bestätigung (neue Eröffnungen, 4+0,04, 2 Seeds, 800 Paare): **-6,5 [-16,3, +3,3]** (Seed 1 +0,4, Seed 2 -13,5). **NICHT BESTÄTIGT**; der Screen-Wert war Auswahlrauschen. Keine Champion-Änderung.

## Nachtrag 16:00 MEZ: Ursache Trainingsziel-Offset
- Viele kurze Feintunings (lr <= 3e-5, um 124 Schritte; darunter deep80, deep20, b1000) änderten die quantisierten FT- und Ausgabegewichte gar nicht (nur einen kleinen Teil der FT-Biases). Diese Spieltests haben praktisch nichts gemessen.
- Trainierte Netze übernehmen aus den Such-Labels eine Skala von etwa 1,07 und etwa +25 cp für die Seite am Zug (Labels gegen Gen13 statisch: Steigung 1,134, Offset +28,5 cp).
- Gen13 mit **nur** +25,6 cp Offset: -28 / -23 Elo (5.000 Knoten; 786 Paare je Seed auf nur 400/386 verschiedenen Eröffnungen, je Eröffnung einmal gewichtet: -28 [-45,-11] / -23 [-40,-6], Rams Auswertung). Das erklärt den b500-Verlust (-25) weitgehend.
- Mit normierten Labels (s-28,5)/1,134: -9,3 [-21,6, +3,0] gegen Gen13, Offset weg; noch nicht stärker.
- NodeTM=1: +10,6 [+2,0, +19,3] bei 4+0,04 (1.000 Paare); unabhängige Bestätigung 10+0,1 (600 Paare): +5,5 [-5,1, +16,1], **Kriterium nicht erfüllt**. Keine Übernahme.

## Nachtrag 22:00 MEZ: Such-Screens und laufende Tests
- night14 (20k Knoten, 2×786 Paare): ProbCut +2,0 [-9,2, +13,2] / -0,2 [-11,1, +10,6]. Die drei anderen Schalter gibt es im MAX-A2-Binary nicht (nicht gemessen; Prozessleck in sprt.py behoben).
- night15 (gepoolt): LowPlyHist -5,1 [-13,1, +2,9]; ContHist4 +5,2 [-2,8, +13,2]; LmrCut -2,9 [-10,9, +5,2]; NMPEvalR=200 -3,3 [-11,2, +4,6]. Nichts bestätigt.
- Läuft: NodeTM-Endtest (night16, 3850 Paare, 10+0.1, vorregistriert); LmrCutoffCnt (Such-Agent, Branch claude/search-agent-20261225): Screen +22,3 [+13,2, +31,5] bei 30k Knoten mit Standardoptionen, Zeitbestätigung gegen MAX-A2-Profil beauftragt.

## Nachtrag 26.12. 04:00 MEZ: LmrCutoffCnt nicht bestätigt
- Zeitbestätigung (Such-Agent, MAX-A2 39f631be, PGO+LTO, Gen13, 10+0.1, 1.200 Paare vorab festgelegt): +2,0 [-5,7, +9,8], 0 Zeitüberschreitungen. **Nicht bestätigt**, bleibt aus. Der Screen (+22,3 bei festen Knoten mit Standardoptionen) war nicht übertragbar.
- Belege: Branch claude/search-agent-20261225, Commit b46b945e, docs/research/lmr-cutoffcnt-tc-20261226/.
