# P0: lokale Pruefung PR #61-#63 (28.12.2026, 12:48-13:35 CET)
Release, clang 23.1.7 (llvm-mingw), 2 Build-Jobs, Tests nacheinander. Rohlogs: gen2-run\n7\operation3600\p0-pr (Kopie D:\Blackthink-Referenzen-20261228\p0-pr-logs).

| | PR #61 d1fff1c0 | PR #62 4d427c6b | PR #63 ab04279a |
|---|---|---|---|
| CTest, Standard-Stapel 1 MB | 12/13 (nnue Stapelueberlauf 0xC00000FD) | 15/19 (nnue, search, uci, n6_stream_data) | 13/14 (nnue Stapelueberlauf) |
| CTest, 8 MB Stapel, Quellcode unveraendert | 13/13 | 18/19 (n6_stream_data) | 14/14 |
| Eigene Tests | Fake-UCI 7/7 | Werkzeugtests 18/18 | Suchtest 60 Suchen, 40 Vergleiche, 0 Abweichungen |
| Default gleich 39f631be (Zug, Tiefe, Knoten, Score, PV; 10 FEN, 200k Knoten, AVG3) | 10/10 | nicht geprueft | 10/10 |

Befunde
1. Ursache der NNUE-Abstuerze: Windows-Standardstapel 1 MB. CMakeLists setzt 64 MB fuer test_search, test_uci u. a., nicht fuer test_nnue. MAX-A2 (64 MB) ist nicht betroffen. Behebung gehoert in den PR (Codex); kein fremder Branch wurde geaendert.
2. Kampagnen-Builds muessen mit -Wl,--stack,67108864 gebaut werden (wie MAX-A2) und brauchen ohne -static die Toolchain-DLLs.
3. AVX2: der vollstaendige NNUE-Test vergleicht skalar gegen AVX2 (inkl. Extremnetze), 0 Abweichungen.
4. Fehlendes Netz: Engine meldet "EvalFile rejected" und rechnet klassisch weiter; der Abbruch liegt beim Harness (PR #61, Fake-UCI-Test bestanden).
5. n6_stream_data: OSError 22 beim Ueberschreiben einer Testdatei unter Windows (Vermutung: noch speicherabgebildet).
6. PR #62: methodische Bindung der Pruefkonfiguration an echte Binaer-, Netz-, Gegner-, Eroeffnungs- und PGN-Belege NICHT erfolgt.

Bewertung: #61 und #63 im Standardbau NICHT bestanden; mit 8 MB Stapel bestanden. #62 offen. Entscheidung beim Owner.

## Nachtrag 13:40: Stapel dauerhaft, Produktionsbuild, PR #62
- Bisher kamen die 64 MB nur aus Build-Skripten (-Wl,--stack,67108864); ein normaler Build erzeugte auch die Engine mit 1 MB.
  Branch claude/operation-3600-prep (ab 39f631be) setzt 64 MB fuer alle Programme in CMakeLists.txt (nur Linker-Einstellung).
  Mit Standard-Flags: alle 15 Programme 64 MB.
- Testsuite dort: 11/12 im ersten Lauf; test_nnue scheiterte an der Sollzahl "bench 5 = 34018". Eingefrorene MAX-A2-Binaerdatei,
  neuer Build und PR #61 liefern alle 34256; Testkonstante angepasst, test_nnue danach vollstaendig bestanden (80 ok). 12/12.
- MAX-A2-Optionen, 10 Stellungen, 200k Knoten: eingefrorene Binaerdatei = neuer Standardbuild in Zug, Tiefe, Knoten, Score, PV 10/10.
- PR #62 (Unterbau): Engine laedt keine gespiegelten Netze ("unsupported feature set"); ohne Netz nur 2/10 gleich 39f631be.
  Nur die Werkzeuge sind verwendbar, die Engine nicht.
