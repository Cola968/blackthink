# Blackthink – privates spielbares Testpaket A016

**25.12.2026 · Research-only, KEIN Upgrade/Champion.** Dieses Paket enthält die unveränderte MAX-A2/Gen13-Referenz und vier spielbare, separat markierte A016-Kontrollen. Alle Gewichte sind exakt vorhandene eigene BNNs, keine neuen Trainingsergebnisse. Das Paket ist privat und nicht zur Veröffentlichung oder zum Austausch des Lichess-Bots bestimmt.

## Welche Version starten?

| Ordner unter `engines/` | Inhalt | Erwartete NNUE-Startbewertung / technischer Smoke |
|---|---|---|
| `00-REFERENCE-MAX-A2-Gen13` | originale MAX-A2 Engine + Gen13-c0 (Referenz, unverändert) | +56 cp, d2d4 |
| `01-RESEARCH-A016-B500-S1-inverse` | tatsächliches B500 s1, reine Ausgabe-Korrektur k=0,9334, Offset −23,9cp | +37 cp, e2e4 |
| `02-RESEARCH-A016-B500-S2-inverse` | wie oben, unabhängiger vorhandener Seed 2 | +38 cp, e2e4 |
| `03-RESEARCH-A016-Gen13-scale-offset` | Gen13, reine affine Kontrolle k=1,0713, Offset +25,6cp | +85 cp, g1f3 |
| `04-RESEARCH-A016-Gen13-offset-only` | Gen13, reine Offset-Kontrolle k=1, Offset +25,6cp | +81 cp, g1f3 |

Alle fünf unter Linux mit UCI-Handshake, `isready`, automatisch geladenem NNUE, exaktem UCI-Profil und legalem `bestmove` getestet, Exitcode 0. Die Eröffnungszüge sind einzelne reproduzierte 5k-Knoten-Smokes, **kein Elo- oder Qualitätsvergleich**. Alle direkten NNUE-Bewertungen stammen aus unveränderten Gewichten; die Research-Binaries korrigieren nur die untrunkierte Ausgabe. A016 war keine neue Trainingsgeneration. Mode1/2/3 sind absichtlich getrennte Binaries, keine UCI-Umschaltung. Nicht als Hauptengine einsetzen.

## Linux – unmittelbar spielbar

Benötigt Linux x86_64 mit AVX2 und BMI2 und Python optional nur für den Smoke. Die Binaries sind für Linux kompiliert (GCC 14.2, dynamisch verlinkt; benötigen glibc 2.38 und libstdc++ mit GLIBCXX_3.4.32); sie sind **keine Windows-.exe**. ZIP vollständig entpacken; der passende `blackthink.bnn` liegt jeweils neben dem Binary und wird automatisch geladen. Beispiel im Terminal:

```bash
cd engines/00-REFERENCE-MAX-A2-Gen13
chmod +x blackthink
./blackthink
```

Dann die UCI-Kommandos nacheinander (Antworten abwarten):

```text
uci
```

Nach `uciok` die Befehle aus `UCI-PROFILE.txt` eingeben, dann:

```text
isready
position startpos
eval
go nodes 5000
```

Nach `readyok` muss `eval` **NNUE** nennen, nicht nur klassische Bewertung; `bestmove` ist eine legale UCI-Zugnotation. `quit` beendet die Engine. In einem UCI-fähigen Schach-GUI als Engine den jeweiligen Binary-Pfad wählen. GUI-seitig die Optionen aus `UCI-PROFILE.txt` setzen (EvalFile am sichersten auf absoluten Pfad zum **passenden** BNN). Für eine normale Partie darf das GUI eigene Zeitkontrolle senden; für vergleichbare Tests immer identische Threads/Hash/Optionen verwenden. Weder Hybrid noch NodeTM aktivieren. Engine-ID ist bei allen fünf absichtlich gleich; im GUI dem Ordner entsprechend umbenennen, damit niemand Kontrolle mit Referenz verwechselt.

## Windows x64 AVX2 (Ryzen 7 5700X)

**Keine fertige Windows-Version enthalten:** Auf dem verfügbaren Cloud-Rechner war weder MinGW-Windows-Crosscompiler noch Wine/Windows vorhanden; der Gaming-PC ist offline. Kein ungeprüftes `.exe` als funktionsfähig ausgegeben. Der Quellcode und der vollständige reproduzierbare Build-Befehl sind enthalten. Windows-Build und Windows-Runtime sind **nicht** getestet; die gleiche Build-Script-Logik wurde für Linux neu kompiliert und 5/5 Smokes erfolgreich ausgeführt.

1. ZIP ganz entpacken, am besten in einen einfachen Ordner, z.B. `C:\Blackthink-A016`.
2. Falls noch kein kostenloser 64-Bit-GCC/MinGW-w64 vorhanden ist, MSYS2 von der offiziellen Seite `https://www.msys2.org/` installieren. Die **UCRT64**-Shell öffnen. In dieser Shell das GCC-C++-Paket installieren (falls MSYS2 selbst Updates verlangt, deren offiziellem Update-Hinweis folgen): `pacman -S --needed mingw-w64-ucrt-x86_64-gcc`. Es entstehen keine Blackthink-Gebühren; hier wurde nichts installiert.
3. In der UCRT64-Shell in den entpackten Ordner gehen: `cd /c/Blackthink-A016`.
4. `bash BUILD.sh windows` ausführen. Das Script verlangt explizit einen `x86_64-w64-mingw32`-Compiler, aktiviert C++20, AVX2, BMI2 und statische GCC/C++-Laufzeitlinks und baut fünf paarweise isolierte Ordner unter `rebuilt-windows/`. Falls der Compiler oder statische Winpthread-Laufzeit fehlt, bricht es mit Fehlermeldung ab; es wird kein Linux-Binary in `.exe` umbenannt. Die gelieferten Linux-Dateien bleiben unverändert.
5. Unter `rebuilt-windows/00-REFERENCE-MAX-A2-Gen13/blackthink.exe` zuerst die Referenz testen. In einem Windows-Schach-GUI den `.exe` auswählen, den jeweiligen `blackthink.bnn` daneben belassen und die angegebenen UCI-Optionen einstellen. Zum Vergleich die anderen vier `.exe` als eigene Engine-Profile hinzufügen. Optional in der Windows-Eingabeaufforderung wie bei Linux starten und `uci`, `isready`, `position startpos`, `eval`, `go nodes 5000`, `quit` eingeben.
6. Wenn Python 3 auf dem PC vorhanden ist, kann der komplette Smoke nach einem Windows-Build automatisch laufen: `python SMOKE.py --engines rebuilt-windows --rebuilt`. Bei Windows ist erst ein solcher tatsächlicher Lauf die Verifikation; die `.exe`-SHA wird natürlich anders sein als die Linux-SHA.

Von Quellcode erneut bauen unter Linux: `bash BUILD.sh linux`, Ergebnis unter `rebuilt-linux/`; dann `python3 SMOKE.py --engines rebuilt-linux --rebuilt`. Das Skript überschreibt nie die geprüften Originale in `engines/`.

## Integrität & exakte Einstellungen

- Basis: MAX-A2 Git-Commit `39f631be163c849088ffe4aa9b77fdf59b7fd0fe`, 22 originale C++-Quellfiles bytegenau gegen private Git-Blob-SHAs geprüft. Referenz-Binary SHA-256 `d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b`, ursprüngliches Gen13-BNN `134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96`.
- Isolierter A016 Source-Patch (nur `src/nnue.cpp` Finalisierung): SHA `e961c428354372817bbcaa328adea0f69783e72930b7a9be8b62697cc137ffad`, private Belege Commit `33c381c41081d2a7e024112449f5159118783ca0`. Unveränderte C++-Source plus isolierte separate Datei `source/src/nnue-affine-research.cpp` sind enthalten, keine andere Suchlogikänderung.
- `VARIANTS.json` enthält exakte Hashes aller fünf Binary/BNN-Paare und den identischen MAX-A2-Testprofil-Optionssatz; `UCI-PROFILE.txt` in jedem Ordner. Weitere Optionen bleiben auf unveränderten UCI-Defaults (vollständige Handshake-Ausgabe in `SMOKE-RECEIPT-LINUX.json`). Threads=1, Hash=64, EvalMode=nnue, NodeTM=0, keine Eröffnungsbücher oder Ponder. `DiagVerifyAcc` ist in dieser UCI-Version nicht als Option exponiert; keine erfundene Option in der Konfiguration.
- `SHA256SUMS` überprüft alle Paketdateien (außer sich selbst): unter Linux `sha256sum -c SHA256SUMS`; unter Windows je Datei mit `Get-FileHash -Algorithm SHA256 <Pfad>` oder im MSYS2-Terminal `sha256sum -c SHA256SUMS`.
- `SMOKE-RECEIPT-LINUX.json` sind echte Linux-Läufe auf den enthaltenen Binaries, `REBUILD-SMOKE-RECEIPT-LINUX.json` belegt zusätzlich 5/5 von Quellcode neu gebaute Linux-Smokes, `A016-TECHNICAL-REPORT.json` die frühere unabhängige technische Kontrolle. Nicht als Match oder Beweis eines stärkeren Netzes interpretieren.
- Kein neues GEN17-Netz, keine Champion-Freigabe, keine Änderungen an Main, keine Kosten. Das Paket bewährt sich nur als spielbares Experiment und Vergleichsbasis.
