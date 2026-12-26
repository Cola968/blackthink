# Lesender Audit, Teil Claude (26.12., Auftrag #57 8090334067)

Basis Engine: `39f631be`. Nur Quellcode und vorhandene Dateien gelesen, nichts ausgeführt oder geändert.
Status: CONFIRMED (im Code belegt), SUSPECT, CLEAR, NOT CHECKED. „Aktiv“ = wirkt in MAX-A2 bzw. in meinem GEN17-Teacher.
Die Zahl der Punkte ist nicht auf „mehrere hundert“ aufgefüllt. Suchteil (search*, TT, SEE, NodeTM, Zeit) prüft der Such-Agent separat.

## A. Teacher (eigener, GEN17): tools/gen17/own_label.py

| ID | Status | Befund | Aktiv | Prio |
|---|---|---|---|---|
| T1 | CONFIRMED | `position fen` ohne Zugfolge: Stellungswiederholungen sind dem Teacher unbekannt | ja | hoch |
| T2 | CONFIRMED | `board_of`: Rochaderechte werden aus der Figurenstellung erfunden (König und Turm auf Grundfeld = Recht vorhanden); BTDATA1 speichert keine Rechte | ja; betroffener Anteil NOT CHECKED | hoch |
| T3 | CONFIRMED | En-passant-Feld nicht gespeichert, geht verloren (`nnue_pack.network_key` dokumentiert das) | ja | mittel |
| T4 | CONFIRMED | Halbzugzähler nicht gespeichert, Teacher sieht immer 0 | ja | mittel |
| T5 | CLEAR | `ucinewgame` je Stellung leert TT und Historien (uci.cpp:201-206) | ja | – |
| T6 | CLEAR | Threads=1, Hash=2; Suchprofil wie MAX-A2 (Hash abweichend, NodeTM aus) | ja | – |
| T7 | CONFIRMED (Code) / NOT CHECKED (Auftreten) | Meldung „EvalFile rejected“ wird nicht geprüft; bei Ladefehler liefe der Teacher klassisch. Netzdatei (134fc41c) lädt mit dem heutigen Binary; aus den Logs ist es für die Läufe nicht belegbar | möglich | hoch |
| T8 | CONFIRMED | Warten auf `readyok` ohne EOF-Prüfung: stirbt die Engine beim Start, hängt der Worker | nur Betrieb | niedrig |
| T9 | SUSPECT | Score = letzte Zeile ohne Bound; `bestmove` kann aus der abgebrochenen nächsten Iteration stammen. Betrifft Flag „Schlagzug“, nicht den Score | ja | niedrig |
| T10 | CLEAR | cp auf ±31000 begrenzt, Matt ±32000 mit eigenem Feld | ja | – |
| T11 | NOT CHECKED | own_targets.py (Perspektive, Sigmoid, Matt-Filter) in diesem Durchgang | – | – |

T1–T4 sind Eigenschaften meiner GEN17-Labels. Wie stark sie die Netze verschlechtern, ist nicht gemessen.

## B. Binaries und Netz

| ID | Status | Befund |
|---|---|---|
| B1 | CONFIRMED | Das als „MAX-A2 39f631be“ bezeichnete Messbinary (speed/pgolto, sha256 caf02bc7…, auch NodeTM-Test) ist aus `bc40eb68` gebaut. Gegenüber 39f631be weichen nur nnue.cpp/.hpp (AVX2-Kachelung, Breiten bis 1024) und ein Testziel ab (git diff; bereits in CALIBRATION-GAP-20261224.md) |
| B2 | CLEAR | Teacher ab ELITE-500K: dieses pgolto-Binary (night4.sh; identische Knotenzahlen laut speed-max.log) |
| B3 | SUSPECT | Teacher für ELITE-100K: build-wide (sha256 8ca4e07f…), gebaut 23.12. 17:41 UTC aus dem Arbeitsstand kurz vor Commit 92886489; exakter Quellstand nicht belegt |
| B4 | CLEAR | Netz gen13-c0 = gen13-s1, sha256 134fc41c… |

## C. Engine-Korrektheit (39f631be)

| ID | Stelle | Status | Befund | Aktiv |
|---|---|---|---|---|
| E1 | search.cpp:317 | CONFIRMED | QStaleLazy=1 überspringt den Pattest; `R5bk/8/5KB1/8/8/8/8/8 b` liefert dann Stand-Pat statt 0 | nein (Standard 0) |
| E2 | search.cpp:492, 552 | CONFIRMED | LiteLegal=1 umgeht die Terminalprüfung bei TT-Cutoff und Reverse-Futility | nein (Standard 0) |
| E3 | search.cpp:131 `minor_index` | CONFIRMED | `bishops << 1` verliert h8 und überlagert per OR Springerfelder | nein (CorrMinor=0) |
| E4 | position.cpp:144-209 `set_fen` | CONFIRMED | Figurenzahl unbegrenzt akzeptiert; `MoveList` (256, movegen.hpp:6-9) schreibt ohne Grenzprüfung. Nur mit konstruierter FEN erreichbar | nein in Partien |
| E5 | nnue.hpp ACC_BOUND_TERMS | SUSPECT | Überlaufschranke gilt für ≤40 Figuren; bei E4-Stellungen Wrap (kein Speicherfehler) | nein in Partien |
| E6 | position.cpp `set_fen` | SUSPECT | Bauern auf Reihe 1/8 und Rochaderechte ohne passende Figuren werden angenommen (Rechte ändern den Hash) | nein in Partien |
| E7 | position.cpp:500-507 `make_null` | SUSPECT | halfmove=0 im Nullzug-Teilbaum, auch die 50-Züge-Regel zählt dort neu | ja |
| E8 | position.cpp:469-529 make/unmake | CLEAR | Schlagen, EP, Umwandlung, Rochade, Schlüssel symmetrisch | ja |
| E9 | position.cpp:238-266 EP-Schlüssel | CLEAR | EP nur gehasht, wenn legal schlagbar; make und compute_key gleich | ja |
| E10 | position.cpp:346-363 `attacked` | CLEAR | Strahlrichtungen und Bitscan passen | ja |
| E11 | position.cpp:367-415 `gives_check` | CLEAR | Abzug, EP, Rochade, Umwandlung behandelt | ja |
| E12 | position.cpp:417-467 legal_after, pins | CLEAR | | ja |
| E13 | movegen.cpp:66-153 | CLEAR | Zugerzeugung inkl. Rochadefelder (nach Lesen; Perft nicht neu ausgeführt) | ja |
| E14 | movegen.cpp:155-194 LegalFilter, has_legal_move | CLEAR | Abkürzung mit Bauernschub ist korrekt | ja |
| E15 | evaluator.cpp:355-419 push/pop | CLEAR | inkrementelle Deltas inkl. Rochade/EP, Königsbucket-Wechsel | ja |
| E16 | evaluator.cpp:312-353 Finny | CLEAR | Cache bei Netzwechsel invalidiert, Differenzbildung stellungsunabhängig | ja |
| E17 | evaluator STACK_SIZE 256 / MAX_PLY 128 | CLEAR | push nur unterhalb MAX_PLY (search.cpp:305, 462) | ja |
| E18 | nnue.cpp evaluate_avx2 | CLEAR | c*w ≤ 32640 (int16), Spuren int32 ohne Überlauf bei H≤512, Summe int64 | ja |
| E19 | nnue.cpp load_memory | CLEAR | Größen, Prüfsumme, Gewichtsgrenzen vor Nutzung geprüft | ja |
| E20 | nnue.cpp feature_index(_kb), output_bucket | CLEAR | Perspektive/Spiegelung konsistent; Python-Parität NOT CHECKED in diesem Durchgang | ja |
| E21 | uci.cpp:148-175 Autoload | CLEAR | nur Datei neben dem Binary; EvalFile überschreibt; Warnung bei fehlendem Netz | ja |
| E22 | uci.cpp:207-212, 351-418 Threading | CLEAR | setoption/position/go stoppen vorher die Suche; Helfer werden gejoint | ja |
| E23 | uci.cpp:225-253 eval/perft/bench während Suche | SUSPECT | laufen parallel zur Suche (keine Datenkorruption gesehen, nur Laufzeit) | nein in Partien |
| E24 | uci.cpp Helper-Reset (204, 292, 301, 319) | CLEAR | Helfer-Historien werden bei ucinewgame/Optionswechsel geleert | nur Threads>1 |
| E25 | uci.cpp:260-268 setoption | SUSPECT | Mehrfach-Leerzeichen in Pfaden werden zu einem | nein |
| E26 | uci.cpp:421-449 bench() Stack | CLEAR | zwei Search-Objekte (je wenige 100 KiB laut Feldgrößen) auf dem Stack; unter 1 MiB geschätzt, nicht gemessen | – |
| E27 | main.cpp | CLEAR | bench-Argumente; Netzfehler führt zu Exit 1 | – |

NOT CHECKED: eval.cpp (klassisch), sha256.cpp, selfplay_main.cpp, Windows-Pfade, Python-Trainingscode, tests/.

## Nachtrag 12:45 MEZ (vorher NOT CHECKED, weiter nur vorhandene Daten)

| ID | Status | Befund |
|---|---|---|
| T2 | Anteil bestimmt | In 33 % der 2,56 Mio. bewerteten Zeilen setzt `board_of` mindestens ein Rochaderecht (Stichproben 300.000 und 20.000; zu 79 % Stellungen mit ≥25 Figuren). Das ist die **Obergrenze** der falschen Rechte: Haben König und Turm nie gezogen, ist das Recht richtig. Der falsche Anteil ist aus BTDATA1 nicht bestimmbar |
| T3 | Anteil begrenzt | Höchstens 9,5 % der Zeilen haben eine Bauernstellung, in der En passant möglich gewesen sein könnte (geometrische Obergrenze) |
| T1, T4 | NOT CHECKED | Anteil/Schwere aus BTDATA1 nicht bestimmbar |
| T11 | CLEAR | own_targets.py: Score bleibt aus Sicht der Seite am Zug, Matt und fehlende Scores werden verworfen, Begrenzung ±2000 cp; Teile müssen lückenlos sein. Sigmoid/Loss liegt im Trainer: NOT CHECKED |
| E28 | CLEAR | eval.cpp: Farbspiegelung, Phase und Vorzeichen konsistent; mit Netz inaktiv |
| E29 | CLEAR | sha256.cpp: Padding und Längenfeld korrekt (gelesen) |
| E30 | CLEAR | selfplay_main.cpp: Suche mit Partiehistorie, Abbruch bei abgelehntem Netz |

Weiter NOT CHECKED: Windows-Pfade, Python-Trainer, tests/.
