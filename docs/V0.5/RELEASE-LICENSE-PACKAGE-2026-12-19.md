# Lizenz und Paket (Closed Source) – Vorbereitung, keine Rechtsberatung, keine Entscheidung
Blackthink bleibt Closed Source (Ihre Vorgabe). Stand der Prüfung = lokale Dateien und Projektdokumente; nichts Externes wurde verändert.
## Bestandteile der Weitergabe
| Bestandteil | Herkunft | Bekannte Lizenz | Erforderlich bei Weitergabe | Status |
|---|---|---|---|---|
| Blackthink-Quellcode/Binary | eigene Arbeit (src/) | Projektlizenz **offen** | Nutzungsbedingungen/EULA (proprietär: Weitergabe, Verbot Dekompilierung/Weiterverbreitung nach Ihrer Wahl, Haftungsausschluss, keine Gewährleistung) | **Entscheidung L1** |
| Netz `blackthink.bnn` (A11W) | eigenes Training auf eigenen Selfplay-Daten und eigenen Labels (LICENSES.md: keine Fremdnetze, keine Fremddaten) | folgt Projektlizenz | Herkunftsvermerk (Trainingsdaten eigen, Hash) | Herkunft dokumentiert, Run-Provenienz A11W nicht erneut geprüft |
| llvm-mingw 20261202: libc++, libc++abi, libunwind (statisch eingebunden) | LLVM | Apache-2.0 mit LLVM-Ausnahme (`LICENSE.TXT` im Toolchain-Ordner) | Die LLVM-Ausnahme befreit Objektcode-Weitergabe von den Hinweis-/Lizenztextpflichten; ein Hinweistext im Paket ist trotzdem empfohlen | nach meiner Lesart unkritisch, **ungeprüft rechtlich** |
| winpthreads / mingw-w64-Runtime (statisch) | mingw-w64 | permissiv (MIT/ZPL-artig; Lizenzdateien liegen nicht im Toolchain-Ordner, nur Gendef/Widl/Make COPYING) | Urheberrechtshinweis im Paket empfohlen/erforderlich je nach Lizenztext | **offen: Lizenztexte beschaffen** |
| Windows-UCRT (dynamisch, Systembibliothek) | Microsoft | System-Redistributable | keine Weitergabe, keine Pflicht | unkritisch |
| python-chess (GPL-3.0-or-later) | nur Werkzeuge (Selfplay-Supervisor, Datenpipeline), nie in der Exe | GPL | Keine Pflicht für die Exe; **juristische Frage**: ob Trainingsdaten/Netz als Werk der Werkzeuge gelten – LICENSES.md: Labels sind Zahlen, nicht geprüft | **Entscheidung L2 (Rechtsrat)** |
| Stockfish 16 (GPL) | nur Auswahl der Eröffnungspositionen (Positionen, kein Code, kein Label) | GPL | keine Weitergabe von Stockfish; Positionen enthalten keinen Text | dokumentiert |
| Gegner (Stash, Koivisto, N5.1 usw.) | nur als Testgegner/Analyse, nie Training | – | keine | getrennt (Ihre Regel) |
## Vorbereitete Unterlagen im Paket
`LICENSE-NOTICE.txt` (aktualisieren: Closed-Source-Hinweis, Drittanbieter-Block LLVM + mingw-w64, Netz-Herkunft), `README.txt`, `SHA256SUMS.txt`, `package-manifest.json`, `BUILD.txt`, `CHANGES.txt`, `uci-handshake.txt`. Offen für Ihre Entscheidung: **L1** Wortlaut der proprietären Nutzungsbedingungen (EULA); **L2** ob für die Weitergabe von Netz/Binary ein Rechtsgutachten zu den GPL-Werkzeugen nötig ist; **L3** Urheber-/Copyright-Zeile und Name; **L4** ob die mingw-w64-Lizenztexte beigelegt werden (ich beschaffe sie aus der Toolchain-Quelle, sobald freigegeben).
Nicht erforderlich laut gelesenen CCRL-Seiten: Quelloffenheit oder eine bestimmte Lizenz.
