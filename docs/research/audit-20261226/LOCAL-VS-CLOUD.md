# Lokal gegen Cloud: Antworten Claude (Fragen 1–4 aus #57 8091518464), 26.12.

Nur vorhandene Dateien gelesen, keine Läufe. Elo verschiedener Tests werden nicht addiert.

## 1. Lokale Gewinne (lokal = Ryzen 7 5700X)
| Art | Vergleich | Ergebnis | TC | Stand | Quelle |
|---|---|---|---|---|---|
| Suche | MAX-A2 gegen Champion MD, gleiches Netz | +69,7 [57,7; 81,9], 500 Paare | 10+0.1 | stärkster Beleg; Rohdaten von mir nicht geprüft | MASTER-ROADMAP Z.295 |
| Suche | dasselbe | +71,4 [49,8; 93,6], 55/157/10, SPRT-Stopp nach 111 Paaren (nach oben verzerrt); 4 Partien neben Exportlast | 30+0.3 | bestätigt Vorzeichen | analysis/night-20261222/MORGENBERICHT.md |
| Suche | dasselbe | +41,0 [17,0; 65,4], 123/201/76 | 1+0.01 | 200 Paare | MASTER-ROADMAP Z.295 |
| Netz+Averaging | Mirror AVG3 extern | 3341 [3328; 3354], 2108 Partien; gepaart +29,4 [10,6; 48,5] gegen A11W (andere Nacht) | 10+0.1 | extern, kein CCRL-Rating; Schritt A11W→AVG3 mischt mehrere Generationen | CALIB-MIRROR-AVG3 |
| Netz | AVG3 gegen Gen16 c0 | −6,8 [−30,5; 15,8], 308 Partien | 10+0.1 | **kein** Unterschied belegt | MASTER-ROADMAP K2 |
| Netz | AVG3 gegen Gen13 c0 | Screen 400 Paare +11,3 [−5,3; 28,0]; zwei SPRT-PASS an der Grenze gestoppt; festgelegte 1000-Paare-Bestätigung: kein Ergebnis gefunden | 25k Knoten | **nicht unabhängig bestätigt** | N7-FOLLOWUP §1 |
| Architektur/Averaging | Mirror, AVG3, AVG5 gegen c0 | +5,2 / +11,3 / +1,3, je ±16 | 25k Knoten | unklar | GEN15-PLAN Z.7 |
| Netzkette | a6f, a8f, a10w, a11w | feste Knoten +70/+78/+74/+24; Zeit 3+0.03 +54/+41/+23 (unklar)/+11 (unklar) | gemischt | frühe Schritte belegt, spätere klein | GENERATION-LEDGER |
| Gesamt | MAX-A2 mit AVG3 extern | 3373 ±20 (670 Partien), Streuung je Gegner 3210–3589 | 10+0.1 | nicht mit 3341 vergleichbar | BENCHMARK-BERICHT |

Hashes: AVG3-Netz 49aef591…, lokales MAX-A2-Binary ee56e54b… (39f631be, clang PGO), Engine der AVG3-Kalibrierung bc3755f5…, A11W dbf0e5be…/af5fc64c….
Einen unabhängig bestätigten Netzsprung „Gen13 → AVG3“ gibt es nach meiner Durchsicht **nicht**.

## 2. Training: lokal gegen Cloud
| Faktor | lokal (erfolgreiche Kette) | Cloud GEN17 (Claude) | Stand |
|---|---|---|---|
| Frische Zeilen je Generation | ~11 Mio. (Gen13: 11,33 Mio. aus 200k Partien) | 0,1–2,5 Mio. | belegt |
| Gesamtpool | bis 56,7 Mio. | 8,56 Mio. Kandidaten, je Arm ≤2,5 Mio. | belegt |
| Expositionen je Lauf | 12–20 Epochen, ~45.000 Schritte bei Batch 16384 (~740 Mio.) | 1–4 Mio. (Batch 8192, ~120–490 Schritte) | **größter dokumentierter Unterschied**; lokale Zahl aus GEN15-PLAN, nicht aus metrics.jsonl geprüft |
| Lernrate | 2e-4 bis 3e-4, QAT | 1e-5 bis 2e-4; bei ≤3e-5 blieben quantisierte Gewichte oft unverändert | belegt (MORGENBERICHT 25.12. §Befunde) |
| Start | Warmstart vom Vorgänger über viele Generationen | einmaliger Warmstart von Gen13 | belegt |
| Teacher | Vorgängernetz, 2.500 Knoten im Selbstspiel | Gen13, 20.000 (teils 5k/80k) Knoten, Stellung ohne Historie | belegt |
| Seeds | AVG3-Lauf: Seed 6, ein Seed | 2 Seeds je Arm | belegt |
| Auswahl/Mittelung | best-Val bzw. Mittel Epochen 18–20 | letzte/frühe Epochen, AVG3/5 ohne Gewinn | belegt |
| Testbasis | 2 Partien parallel, 8 Kerne | 3–4 parallel, 4 Kerne | belegt |

Fehlt: metrics.jsonl/config der lokalen Läufe außer AVG3, lokale Teacher-Logs, die lokalen Packs selbst (nur PC).

## 3. Treffen T1–T4 auch die lokale Pipeline?
- **Nach Quellcode nein für den nativen Generator** (src/selfplay_main.cpp, 39f631be): Suche auf der laufenden Partie mit `g.hist`, Position behält Rochade, EP, Halbzugzähler. Die Labels entstehen **vor** der Speicherung; dass BTDATA1 diese Felder nicht speichert, ändert den gespeicherten Score nicht. Byte-Gleichheit zum Python-Generator ist in STRENGTH-PLAN dokumentiert (600/600).
- NOT CHECKED: ob das tatsächliche lokale Binary (bt_selfplay.exe a020c018…, BTD-Modus) genau diesem Stand entspricht; ob Nachbewertungen (Label400, Teacher-Residual) einzelne Stellungen ohne Historie bewertet haben. Anteil/Schwere: keine Daten.
- Netz-Ladebestätigung: der native Generator bricht bei abgelehntem Netz ab (kein stiller Rückfall). Python/UCI-Pfad: NOT CHECKED.
- Zweiter Unterschied: der native Generator nutzt nach diesem Quellstand Standard-Suchparameter (HistPrune aus), mein Teacher das MAX-A2-Profil (HistPrune an, Mattrisiko).
- Die Elo-Wirkung von T1–T4 ist unbekannt; T1–T4 erklären die Stagnation nicht nachweislich.

## 4. Suchgewinne
- Lokal mit Zeitkontrolle belegt: nur das MAX-A2-Paket als Ganzes (Tabelle 1). Einzeloptionen: LmrAdapt +2,6 [−14,8; 20,1], Razor −11,3 [−30,2; 7,5] (Ablation, unklar).
- Cloud: **kein** Zeitkontrollgewinn. LmrCutoffCnt +2,0 [−5,7; 9,8], LmrTTNoisy +5,1 [−2,5; 12,6], NodeTM frühere 10+0.1-Probe +5,5 [−5,1; 16,1] (Endtest läuft). Screens mit festen Knoten oder Standardoptionen (z. B. +22,3) sind nicht mit MAX-A2 unter Uhr vergleichbar.
- NPS: lokal MAX-A2 1,78 Mio. gegen MD 1,98 Mio. (1+0.01-Test). Cloud: 1,55 Mio. (0,4 s, 3 Partien, Forschungsnetz) – andere Hardware, Netz und Messart, **nicht vergleichbar**. Knoten/Zug: lokal und Cloud fehlend.

## Kurz
| Faktor | Beleg für Ursache der Stagnation |
|---|---|
| Weit weniger Trainingsexpositionen und frische Daten | plausibel, stärkster Unterschied; nicht isoliert getestet |
| Keine Generationenkette | plausibel |
| Labels ohne Historie (T1–T4) | belegt als Fehler, Wirkung unbekannt |
| Andere Hardware/TC/Parallelität | erschwert Vergleiche, erklärt keinen Netzunterschied |
| Lokaler Fortschritt selbst | zum Teil kleiner als gedacht: großer belegter Sprung ist die Suche (MAX-A2); späte Netzschritte sind unklar |
