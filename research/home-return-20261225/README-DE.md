# HOME RETURN – Blackthink (privat, Research Only)

**Keine Champion-/Main-/Bot-Änderung.** Ausgangspunkt ist exakt MAX-A2 Commit `39f631be163c849088ffe4aa9b77fdf59b7fd0fe`, nicht ein ungesicherter neuer Suchstand. Das Manifest enthält Quell-SHAs, Gen13, die vier echten E050-Modelle (2.5k und 20k, zwei Seeds), den fehlenden AVG3 und die bisher belegten Ergebnisse. Night14-Patches bleiben separate, einzeln schaltbare Forschungsartefakte bis echte Receipts vorliegen.

## Vor der Rückkehr: was ist wirklich vorhanden?
- Original Gen13: `134fc41c…`, aus dem privaten Wiederherstellungsbranch; die E050-BNNs sind anhand der **exakt verifizierten Deltas** byteidentisch rekonstruierbar. Der kurze Lauf veränderte nur 8 Integer-Biaswerte, keine nachgewiesene Spielstärkeverbesserung. Nie als Champion einsetzen.
- AVG3: **nicht in der Cloud gefunden**. Erwarteter Original-BNN SHA256 `49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22`. Die Original-PT-/18,19,20-SHAs stehen im Manifest. Hashes sind keine Gewichte. Lokal die exakte vorhandene Datei angeben; keine Rekonstruktion aus Hashes.
- Mehrere frühere stärkere Such-/Netz-Experimente bleiben separat. Die noch ausstehenden Gate-/Holdout-Nachweise sind ausdrücklich nicht bestanden.

## Windows-PC: erst Dry-Run, danach bewusst ausführen

1. Privaten HOME-RETURN-Branch in einem separaten Research-Worktree bereitstellen (kein Main/Champion-Checkout überschreiben). Die vorhandenen beiden BNNs aus dem lokalen Bestand nutzen; alternativ das exakte Gen13-BNN aus dem bereits autorisierten privaten Recovery-Commit. **Kein automatischer Download** in den Scripts.
2. In PowerShell, aus dem Repo-Root, zunächst **nur**:
   ```powershell
   .\research\home-return-20261225\HOME-RETURN.ps1 -Gen13Path "C:\Blackthink\gen13-c0.bnn" -Avg3Path "C:\Blackthink\h512-n7a-g14m-avg3.bnn"
   ```
   Der Dry-Run prüft die Source-/BNN-/Delta-SHAs. Fehlendes AVG3 wird als BLOCK gemeldet; keine Dateien geschrieben, kein Prozess gestartet, keine GPU- oder Power-Einstellungen geändert.
3. Erst wenn die Pfade stimmen und der PC frei ist, mit vorhandenem Windows x64 MinGW-w64 GCC (z.B. MSYS2 UCRT64) und Python:
   ```powershell
   .\research\home-return-20261225\HOME-RETURN.ps1 -Gen13Path "C:\Blackthink\gen13-c0.bnn" -Avg3Path "C:\Blackthink\h512-n7a-g14m-avg3.bnn" -BuildDir "C:\Blackthink\home-return-research" -Execute
   ```
   Baut einen eigenen Windows-x64-AVX2/BMI2-Binary, rekonstruiert alle vier echten Modelle byteidentisch und startet 1-Thread/64MB/5000-Knoten-UCI-Legality-Smokes. Falls AVG3 fehlt, laufen Gen13/E050-Smokes getrennt weiter. Windows-Runtime bisher nicht getestet; kein Linux-Binary wird als .exe ausgegeben.
4. Optional erst nach erfolgreichem Smoke: `-RunMatch -OpeningsTsv <fresh, lokal auf Ausschlüsse geprüfte TSV>` (Spalten: eindeutige ID, exakte Start-FEN nach 12 Halbzügen, 12 legale UCI-Züge, TAB-getrennt; max.64 Paare pro Netz standardmäßig, mit `-MaxPairs` begrenzt). Der separate native Driver prüft eindeutige Starts, vollständigen Replay und meldet tatsächliche 20k-Knotenarbeit, beide Farben, Caps/Overruns in Rohlogs. Keine geschützten Tests, keine Zeitmessung neben anderer Last; keine automatische Elo- oder Champion-Freigabe. Ein fehlender oder falscher AVG3-SHA stoppt den Vergleich.

## Schutzregeln

Der Home-PC bleibt bis zu deiner Rückkehr aus. Das Paket führt **keine GPU-Arbeit** aus, ändert keine Power-Limits oder vorhandenen Supervisors und startet nichts automatisch. Vor jedem künftigen GPU-Training bestehende 100-W-Grenze, Pause ab80°C, Abbruch ab83°C und lokale NERAL-Koordination bewahren; außer diesem Paket. Kein gleichzeitiges Training und Gaming/zeitkritischer Strength-Test. Windows-Scripts melden jeden Build-/Runtime-Fehler, statt ihn als Erfolg zu zählen.

## Reproduzierbarkeit

Alle Belege sind privat im Manifest verlinkbar; E050-Delta/Restorer liegen im selben Branch unter `research/fresh-e050-20261225/`. Genau die SHA-gepinnten Grundlagen und keine unbekannten Modelle benutzen. Die portable `home_return_check.py` dient als unabhängige read-only Dry-Run-Prüfung; lokaler Windows-Test wird vor der Rückkehr ausdrücklich nicht behauptet.

## Optional: E051-Budgetfolge

Die vier E051-Netze stammen ausschließlich aus der separaten autorisierten frischen E050-Forschungsmenge, 16 statt4 Epochen (368 statt92 tatsächliche Steps, LR unverändert 3e-5). Integer-Featureänderungen sind jetzt tatsächlich vorhanden (34.191–35.616 FT-Werte je Modell), Outputmatrix weiterhin unverändert. Q3 bestanden; der abgeschlossene unabhängige Fixed-Node-Screen zeigte keinen bestätigten Gewinn (768 Partien). Vier exakt wiederherstellbare BNNs (kompakte gzip-Deltas gegen dasselbe Gen13) und Reports unter `research/fresh-e051-20261225/`. Optional beim bewussten Windows-Smoke `-IncludeE051` ergänzen; **nicht** Standard oder Champion. Die separat bereitgestellten E051-Netze ersetzen AVG3 nicht. Die Remote-Receipts stehen in `REMOTE-RECEIPTS.json`: Codespaces tatsächlicher gepinnter Build/5 UCI, verifiziert gestoppt; Kaggle ausschließlich synthetische dual-T4-H768/H1024-Pipeline-Technik, kein Blackthink-BNN/Elo.

### Nachtrag: zweite unabhängige Codespaces-Regression und E058

Zweite Remote-Session: 4/4 E051-Netze wieder exakt restauriert/UCI bestanden, Vergleichsprogramm kompiliert und leerer Panel-Dry-Run bestanden. Vollständiges unverändertes CTest **nicht** bestanden: zuerst 5 Pass, SEE fehlende Python-Abhängigkeit, ein GCC13-Test nicht gebaut, Haupt-NNUE nach120s abgebrochen, vier noch nicht gestartet. Gezielter, isolierter Test-only Fix TEST-ONLY-GCC13-FUTILITY.patch (ein <sstream>-Include vor private-Makro) plus temporäre python-chess-Abhängigkeit; 6/6 gezielte Tests bestanden. Zusammen11 verschiedene Tests, ein Haupt-NNUE-Test unvollständig. Keine Engine-/Produktionssource geändert, Codespace Shutdown verifiziert. Details in REMOTE-RECEIPTS.json; Windows-Stack beim Build auf64MiB gesetzt (Runtime weiterhin ungetestet).

E058 w1-LR2× tatsächlich trainiert: 117/106 Integer-Outputmatrixwerte ändern sich gegenüber 0 bei uniformem E051, aber tatsächlicher neuer Paarvergleich zeigt **keinen verlässlichen Gewinn** (strikte 46,05% gegen uniform). Artefakte privat unter research/fresh-e058-20261225/, ausschließlich Forschungsmodelle und nicht als Standard. Der bisherige Windows-Testpfad aktiviert E058 nicht. Alte Kaggle-BTNN-v2 H768/H1024-Python-Exporte waren technisch erfolgreich, aber der dortige C++ Loader hat das Format abgelehnt; kein Engine-PASS behauptet.

### Aktuelle V3-Wide-Kompatibilität

Der getrennte private Quellstand bd20510898f79f3e14fa7063b28bc2f1e5420fd4 wurde auf Dot lokal exakt gebaut: synthetische A3 H768/H1024, neutraler Start 16/16 parity, je32 Schritte mit Resume, gültiges V3/arch3/feature3 und Q3/C++ 16/16 PASS. **Dieser synthetische Lauf war rein technisch; danach wurden echte breite Forschungsmodelle exportiert, siehe Nachtrag. Kein bestätigter Elo-Beleg.** Codespaces Original V3-Regression6/7, alter nicht-mirrored v2/H1024-Test erwartet fälschlich gültige Datei. Separater test-only Patch TEST-ONLY-V2-WIDE-REJECTION.patch bewahrt H32/256/512-Parität und verlangt explizite Ablehnung von H768/H1024 v2-A2, gezielter CTest PASS. Keine Änderung des Loaders. Der originale MAX-A2-Home-Return-Build wird davon nicht verändert; v3 wide engine bleibt getrennt.


### Abschlussstand 20:33 MEZ: welche Versuche du **nicht** erneut ausführen musst

- E062 H512/H768/H1024 (own A3-N7-A, nicht AVG3): 6 echte BNNs, 512 gepaarte Spiele, kein Gewinn. Drei breite Funktionen mathematisch identisch; H768/H1024 tendenziell langsamer. E064: 48M tatsächliche Knoten, starke A/A-VM-Schwankung, kein präziser Breitenkostenbeweis.
- E065 unterschiedliche aktive Eingänge: Gradient vorhanden; trotz Float-Deltas kein neuer Integer-Ausgang (Quantisierungsgrenze). Keine weiteren Spiele.
- E066 zusätzliche Output-Updates 2×: tatsächliche neue Funktion, 234/236 neue Integergewichte; **256 Spiele gegen H512 zeigen negative Punktwerte in beiden Seeds**, kein Zeit-Nachtest. 98% Zusatzfunktion durch Materialbucket-Mittelwert erklärbar. Niedrigerer Loss ist hier kein Elo-Beleg.
- E068 Output-Projektion: gemeinsame Verschiebung reduziert; verbleibender echter positionsabhängiger Beitrag nicht groß genug für ein weiteres Spiel. E069 schmaler Gen13 mit bucketweise train-only Wahrscheinlichkeitsanker: keine Verbesserung gegen E051-20k-Kontrolle.
- E070/E071: tatsächliche zusätzliche eigene 80k-Labels aus den exakt geprüften frischen Zugfolgen. 80k-Teacher liegt deutlich näher am Gen13-200k-Referenzproxy; **trotzdem kein besserer trainierter Kandidat im matched 20k/80k-Export-Gate**. Kein Spieltest, keine Wiederholung identischer/toter Funktionen.

**Stand heute:** kein allgemein nachgewiesener Elo-Gewinn seit ausgeschaltetem PC; MAX-A2/Gen13 bleibt der exakt wiederherstellbare Vergleich. Die exakten AVG3-Dateien müssen lokal bereitgestellt werden. NodeTM bleibt Claudes eigener separater Bestätigungstest, keine Beförderung aus einem Zwischenstand. Normbig/E045 und Champion-Holdouts bleiben gesperrt.

#### Optionale forensische Modellrekonstruktion (kein Standardtest, keine GPU)

Nur wenn du einen der bereits verworfenen Forschungsversuche reproduzieren willst: Die folgenden Python-Restorer benötigen NumPy und die exakten privaten Originaldateien; sie laden nichts aus dem Internet. E062→E065→E066/E068 ist die vollständige BNN-Kette. Verifizierte SHA-Pfade im Manifest, Ordner vorher anlegen, keine vorhandenen Modelle überschreiben.

```powershell
$R = "C:\Blackthink\repro-research"
python .\research\fresh-e062-width-20261225\portable_width_models.py --original "C:\Blackthink\n7a-mirror-seed1.bnn" --deltas .\research\fresh-e062-width-20261225\PORTABLE-GITHUB --out "$R\E062"
python .\research\fresh-e065-active-width-20261225\portable_active_models.py --e062-dir "$R\E062" --deltas .\research\fresh-e065-active-width-20261225\PORTABLE-DELTAS --out "$R\E065"
python .\research\fresh-e066-new-output-lr-20261225\portable_e066_models.py --e065-dir "$R\E065" --deltas .\research\fresh-e066-new-output-lr-20261225\PORTABLE-DELTAS --out "$R\E066"
python .\research\fresh-e068-projected-output-20261225\portable_e068_models.py --e065-dir "$R\E065" --deltas .\research\fresh-e068-projected-output-20261225\PORTABLE-DELTAS --out "$R\E068"
python .\research\fresh-e069-bucket-anchor-20261225\portable_e069_models.py --original "C:\Blackthink\gen13-c0.bnn" --deltas .\research\fresh-e069-bucket-anchor-20261225\PORTABLE-DELTAS --out "$R\E069"
python .\research\fresh-e070-e071-depth-20261225\portable_e071_models.py --original "C:\Blackthink\gen13-c0.bnn" --deltas .\research\fresh-e070-e071-depth-20261225\PORTABLE-DELTAS --out "$R\E071"
```

Die A3-Wide-Modelle ausschließlich mit dem gepinnten, getrennten v3-Research-Loader testen. Die MAX-A2-Home-Return-Scripts aktivieren sie nicht. Die lokalen vollständigen Checkpoint-/Optimizer-Archive sind zusätzlich per SHA gesichert; auf GitHub liegen reproduzierbare BNN-Deltas, keine neue Rohdatenübertragung. Keine automatische Champion-/Windows-/GPU-Integration.

**AG10 unabhängiger Codespaces-Check (20:37 MEZ):** 14/14 A3-Forschungsnetze (E062/E065/E066/E068) tatsächlich bytegenau aus privatem originalem N7-A restauriert; aktueller gepinnter V3-Release-Build lädt alle vier E066/E068-H768 und liefert legale UCI-Züge. Codespace verifiziert gestoppt, gemeldete Nettokosten $0. Details in AG10-PORTABLE-REMOTE-RECEIPT.json. Weiterhin kein Windows-Test oder Elo-Nachweis.
