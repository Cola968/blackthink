# AVG3-Rückkehrpaket (vorbereitet 25.12.2026, noch nichts mit AVG3 gemessen)

AVG3 (`h512-n7a-g14m-avg3.bnn`, BT-A3) liegt nur auf dem PC des Besitzers. Alle bisherigen Werte gelten für Gen13.

## 1. Sichern und Identität prüfen (vor allem anderen)
    python tools/avg3/intake.py <gen2-run> <neuer-Backup-Ordner> --engine <blackthink.exe>
Liest die Quelle nur, kopiert in einen neuen Ordner, prüft jede SHA-256 gegen das Handover, schreibt `intake-receipt.json`.
Bei `pass: false` nicht weitermachen. Original-Trainingsdaten anhand der Pack-Manifeste im Handover separat prüfen
(pack-auto-14-train-p4: d7e890e1...). Nur mit avg3.bnn sind Spieltests möglich; exaktes Weitertrainieren (Optimizer-Stand) braucht epoch-20.pt.

## 2. Engine bauen (MAX-A2-Quelle 39f631be)
    git checkout 39f631be
    cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_CXX_FLAGS=-march=znver3 -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=ON -DCMAKE_EXE_LINKER_FLAGS=-static
    cmake --build build --target blackthink
Toolchain wie in docs/N5-W39-ACCEPTANCE.md (llvm-mingw, znver3, AVX2, LTO). **Unter Windows ist dieser Befehl für 39f631be nicht erprobt.**

MAX-A2-Optionen (beide Seiten): `Hash=64 Threads=1 PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1`.

## 3. Vorab festgelegte Matches (in dieser Reihenfolge, je eigener Lauf, keine Nebenlast)
Alle: tools/sprt.py, 10+0.1, `--no-sprt-stop`, `--state`, neue gepaarte Eröffnungen (gegen Holdouts geprüft), Zeitverluste zählen,
Concurrency höchstens (physische Kerne - 1). Bestätigt nur, wenn das gepaarte 95-%-Intervall über null liegt.

| Nr. | Kandidat | Basis | Paare |
|---|---|---|---|
| M1 | AVG3 | Gen13, gleiche Engine und Optionen | 1200 |
| M2 | AVG3 + zeitbestätigte Suchoption(en), einzeln | AVG3 ohne diese Option | 1200 je Option |
| M3 | AVG3 + alle in M2 bestätigten zusammen | AVG3 MAX-A2 | 1200 |

M2 nur für Optionen, die auf Gen13 unter Zeitkontrolle bestätigt sind (Kandidaten am 25.12. offen: NodeTM, LmrCutoffCnt).
Elo-Werte werden nicht addiert; nur M3 zählt für die Kombination. Keine automatische Beförderung.

## 4. Training danach
Rezept seed 6, BT-A3 H512, 20 Epochen, Batch 16384, QAT, LR 2e-4 -> 2e-5, Start aus h512-a13c0-best.pt (Handover, config.json).
Neue Daten getrennt von den Originalpacks, Train/Dev/Test getrennt, nur freigegebene Daten.

## Zurücknehmen
Alles liegt in neuen Ordnern bzw. auf Forschungsbranches; es wird kein Original überschrieben und kein Standard geändert.
