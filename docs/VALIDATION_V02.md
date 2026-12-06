# Abstimmung der QA-Korrekturen mit V0.2

Der Integrationsbranch `codex/validation-v02` setzt direkt auf `e03650126bf68c7e7b45c2c18c9c4677a6a9f985` aus `claude/search-v02` auf. Die Linux-Protokolle aus dem Entwicklungsbranch dokumentieren die gemeldeten Testergebnisse. Windows-Release, Suchmessung und Partien wurden unabhängig am unveränderten V0.2-Commit ausgeführt. [Entwicklungsstand](https://github.com/Cola968/blackthink/tree/claude/search-v02) · [Unabhängige Windows-Baseline](https://github.com/Cola968/blackthink/tree/codex/benchmarks/docs/benchmarks/v0.2-ryzen5700x)

| Integrationscommit | Inhalt |
|---|---|
| `bffc0f1` | V0.1-Korrekturen für En-passant-FEN, Zähler und Perft-Tiefe 0. Die V0.2-Erweiterungen für Zobrist-Schlüssel bleiben in FEN, Make und Undo erhalten. |
| `34f6719` | Königsfeld bei der Legalitätsprüfung wiederverwenden. Der berichtete Geschwindigkeitsgewinn stammt aus der V0.1-Perft-Messung. |
| `48b692c` | Den En-passant-Anteil des Wiederholungsschlüssels nur bei einer legalen Schlagmöglichkeit setzen. Neue Regressionstests decken senkrechte und waagerechte Fesselung, einen weiterhin legalen zweiten Schläger und beide Farben ab. |

Der unveränderte V0.2-Commit scheitert an beiden neuen Tests für unerlaubte En-passant-Schläge. In diesen gültigen Stellungen veränderte ein vorhandenes En-passant-Ziel den Schlüssel, obwohl der Schlag den eigenen König im Schach stehen ließe. Dadurch konnte eine gleichwertige Stellung für die Wiederholungszählung einen anderen Schlüssel erhalten. Der Integrationsstand prüft den hypothetischen Schlag auf Königssicherheit und erhält dabei die inkrementelle Schlüsselaktualisierung. [FIDE-Schachregeln, Artikel 9.2.3](https://handbook.fide.com/chapter/e012023)

Der integrierte Windows-AVX2-Release und der separate Build mit ASan und UBSan bestanden alle drei CTest-Suiten einschließlich der neuen Regressionen. Der Vergleich mit `python-chess` bestätigte 19 571 Stellungen und 584 212 Nachfolgezustände mit Seed 571407. Die unabhängige UCI-Probe bestand ebenfalls. Der eigene Integrationsbranch ermöglicht die Übernahme der Änderungen durch den Entwicklungsstand. Die Messdaten zur Spielstärke beziehen sich auf den unveränderten Baseline-Commit.
