# Blackthink V0.5 N1 – unabhängiger Abnahmebericht

Stand: 2026-12-08. N1-Plan und Quellstand referenziert auf `claude/nnue-v05` Commit `a0700a878a4e753ade23b7d69c19833d2a7b0e85`. Die Quelldateien wurden aus dem verifizierten Snapshot rekonstruiert; diese Arbeitskopie ist kein vollständiger Git-Checkout und daher wird kein lokaler Git-Ref behauptet.

## Windows-Fixes und Build

Audit-Branch: `codex/nnue-v05-windows`; zuletzt verifizierter Branch-Commit `24d89e6d8198a9f00472234caa51e934b8390316`. Enthält native Windows-Fixes für Python3/CMake-Erkennung, Runtime-PATH, aligned allocation/free und Checkpoint-Flush sowie Datenpipeline/QAT-Änderungen. `main` und Claude-Branches wurden nicht verändert.

Windows-Release-Build: `build-n1-release/blackthink.exe`, SHA-256 `8d4bf738d1f8bdb8d64c548755b98fb14cd3837672e98d9b600f39316a9236fc`; UCI-ID `Blackthink 0.4`, `EvalFile` wird akzeptiert. QAT-Netz: `n1-v0.5-h128-qat.bnn`, SHA-256 `5ff906d65d610a81e4cc643c652a574ea010d68e3ec7abb53ca6e3cf47d355dd`; internes BTNN-Checksum `5723d91a1b63c9a6551b4d180aebf75ac7609234b2e449a9e3afeb0516c8ee0a`.

## N1-Daten

Konfiguration gemäß Plan: Seed 4242001, 2000 Suchknoten, 8 zufällige Eröffnungshalbzüge, Sampling alle 4 Halbzüge, Hash 16 MiB, 1 Thread je Partie, maximal 300 Halbzüge. 10.000 Self-Play-Partien wurden in 801,5 s (748,6 Partien/min) abgeschlossen; 276.512 Rohpositionen, 65.444.382 Bytes. Raw manifest SHA-256 `c83244d32d3fa048dcbafd3a266d9c1392ffb46af14750d1f5548221a39a3fa3` bindet die einzelnen Rohdateien ein.

Filterausgabe: 169.383 Positionen (152.539 Training, 16.844 Validierung). Dataset manifest SHA-256 `07d994949fa15603403e92fa5564e8d6ddcb99c833eea3a7ded1d56e14a2d6f7`; Pack manifest SHA-256 `69f501dbb3f6ac14d039f077982f986907f76546304d79ff7f6a25e83c9c1965`. Unabhängige D1–D5-QC wurde nach Abschluss erneut ausgeführt und bestand. D2: 0 Leaks zu 3.179 Evaluationsöffnungsstellungen. D3: Spearman Score-Bin gegen mittleres Partieergebnis 0,9701, 21 Bins, keine unbekannten WDL. D4: alle acht Trainings-Buckets mindestens 500 Positionen. D5: keine doppelten Trainingspositionen.

Zwei nicht abgeschlossene Suchen lieferten keinen Score. Sie wurden als fehlender Score markiert und ausgeschlossen; Werte wurden nicht erfunden.

## Training und Export

RTX 4070, CUDA-fähiges PyTorch 2.15.0+cu132/CUDA 13.2; GPU-Läufe nacheinander, kein paralleles GPU-Training. Sechs vorregistrierte H=128-Läufe (Batch 1024, 60 Epochen, Seed 1, LR 0,001/0,003/0,01 × WDL-Lambda 0/0,25) liefen durch. Die reine Float-Trainingskonfiguration verfehlte die Export-Nähe: mittlerer Fehler 7,23 cp (Grenze 5 cp); WD-Varianten verbesserten dies nicht ausreichend. Deshalb zusätzliche, klar als Planabweichung gekennzeichnete QAT-Feinabstimmung (WD 0,1, LR 0,001, Lambda 0, H=128, 60 Epochen; ausgewählter Checkpoint Schritt 1332, Validierungsverlust 0,00221049).

Q1 Engine-Laden: bestanden. Q2 Python/Engine-Integervergleich: 0/6 Abweichungen. Q3 auf 16.844 Validierungspositionen: Mittel 0,4994 cp, P99 0,9900 cp, Maximum 0,9999 cp; bestanden. Checkpoint und Rohdaten sind lokal gesichert und separat SHA-256-gehasht.

## SPRT gegen SEEQ

Der im N1-Plan erwartete SEEQ-Binary-Hash `8e54ebefa9a13ef5dfa053354aae10ff516c73c79cda9b958c14e70688f9dff7` wurde nicht gefunden. Als transparent ausgewiesene Ersatzreferenz wurde SEEQ aus Quellcommit `8b3ed66a83bcc50960bb40589b2a62865c8a02c1` gebaut: SHA-256 `6d6aadb3f891471f73dcc307e6b461f17f1e87a4812b03ca2d669c30c0767633`. Die Messung gilt nur gegen dieses reproduzierte Binary, nicht gegen den fehlenden Plan-Hash und nicht als CCRL-Elo.

Vollständiger vorregistrierter Lauf: Kandidat mit QAT-Netz gegen das genannte SEEQ-Binary; 3+0,03, 3 parallele Spiele, Hash 128, gepaarte Eröffnungen mit Farbwechsel, H0=0 Elo, H1=+10 Elo, alpha=beta=0,05, mindestens 30 und maximal 400 Paare. Laufzeit 2122 s; 400 Paare/800 Partien. Kandidaten-W/D/L **280/219/301**, Pentanomial [59, 88, 117, 87, 49], Zeitverluste 0/0. Relative Elo **−9,1** mit 95-%-KI **[−30,1; +11,8]**; LLR **−1,24** innerhalb der Grenzen [−2,94; +2,94]. SPRT-Ergebnis: **INCONCLUSIVE**. Weder Vorteil noch Regression ist statistisch bestätigt; das Ergebnis unterstützt keine Freigabe mit behaupteter Spielstärkeverbesserung. Die 800 Partien im PGN wurden unabhängig eingelesen: keine Fehler, keine illegalen Züge, keine unvollständigen Ergebnisse. Der JSONL-Zustand enthält 400 Paarungen.

## Teststatus

Nach den finalen QAT-Codeänderungen lief der vollständige Windows-CTest-Lauf seriell: **7/7 bestanden** (`perft`, `search`, `uci`, `see`, `sprt`, `nnue`, `nnue_train`), Gesamtdauer 112,60 s. Der QAT-Exportvergleichstest ist damit ebenfalls im vollständigen Lauf enthalten. Ein früherer fokussierter Trainings-Testlauf bestand 10/10; QAT-Äquivalenzprüfung wurde zusätzlich separat bestanden.

## Artefakte und Grenzen

Rohpartien (10.000 Dateien), Dataset, Pack, sechs Sweep-Läufe, QAT-Checkpoint, Export-Netz, SPRT-PGN, restart-sicherer SPRT-Zustand und Prüfsummen verbleiben lokal unter `outputs/n1-2026-12-07`. `artifact-checksums.sha256` enthält die SHA-256-Prüfsummen wesentlicher Eingaben und Ergebnisse. Die N1-Freigabe/Spielstärke bleibt **nicht bestätigt**, da der SPRT bei 400 Paaren innerhalb der Entscheidungsgrenzen endete und das erwartete SEEQ-Binary fehlte. Kein GPU-Training läuft.

