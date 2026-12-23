# Latest results / Neueste Ergebnisse

This file is the entry point for the newest measurements. The results are NOT on `main`.

## Running now (2026-12-23, updated 11:05)

- Coordination with Codex (fingerprints, slots): branch `claude/n6-nnue-repair`, file `docs/coordination/CLAUDE-TO-CODEX-20261223.md` (commit `e231d528`)
- DataForge B vs A (fixed 25k, 2000 games): +1.9 Elo [-8.2, +12.0], no advantage shown. C and D vs A running.
- Label pilot (20,000 positions, error vs 200k-node search): stored 2.5k labels 0.00318, 10k 0.00202, 40k 0.00089, 100k 0.00038. Internal label measure, not playing strength.
- Data audit and pilot code: branch `claude/dataforge-ultra-qs`.
- H768 v3 first campaign queued; thermal scaling test queued. CPU temperature reaches 90 C under load: load is limited by a temperature guard.

## H768 priority tests 2026-12-23

- Branch: `claude/analysis-calib-mirror-20261222`
- Commit: `bc4b04eb28084701d69a2eaa0b28276fc7ddc289`
- Folder: `analysis/h768-20261223/`
- Read: `H768-BERICHT.md`

- best768-vs-best512-fixed: pairs 1000 games 2000  W/D/L 452/1078/470  penta [41, 261, 427, 217, 54]  Elo -3.1 [-13.1, +6.8]  LLR -1.09 (-2.94, 2.94)  forfeits c/b 0/0
- best768-vs-final768: pairs  600 games 1200  W/D/L 299/621/280  penta [34, 124, 256, 161, 25]  Elo +5.5 [-7.4, +18.5]  LLR +0.34 (-2.94, 2.94)  forfeits c/b 0/0
- best512-vs-final512: pairs  600 games 1200  W/D/L 306/609/285  penta [28, 141, 237, 170, 24]  Elo +6.1 [-6.8, +19.0]  LLR +0.41 (-2.94, 2.94)  forfeits c/b 0/0
- Speed H768 vs H512 (run time, equal nodes): -6.63 % [-8.14, -5.09]

## Night 2026-12-22/23

- Branch: `claude/analysis-calib-mirror-20261222`
- Commit: `443a91b7efbfe7e5fc02b9b37f0c937f111648fe`
- Folder: `analysis/night-20261222/`
- Read: `README.md`, `MORGENBERICHT.md`, `BENCHMARK-BERICHT.md`
- Direct link: https://github.com/Cola968/blackthink/tree/claude/analysis-calib-mirror-20261222/analysis/night-20261222
- Research analyses and masterplan: branch `claude/n6-nnue-repair`, folder `docs/night-20261222/agents/`

## Kurzfassung (interne Messungen, kein CCRL-Ergebnis)

| Test | Ergebnis |
|---|---|
| MAX-A2 gegen Champion, 30+0.3, 222 Partien | +71,4 Elo [+49,8; +93,6], bestanden |
| Schätzung auf CCRL-Blitz-Skala, 670 Partien (10+0.1) | rund 3370; je Gegner 3210 bis 3589 |
| Stockfish 8 / 9 / 10 / 11 / 12 (Punkte) | 52 / 44 / 24 / 34 / 12 % |
| Stockfish 15 / 17 / 19 (Punkte) | je 8 %, kein Sieg |
| H768 v2 gegen H512, feste Knotenzahl, 2000 Partien | -6,8 Elo [-17,0; +3,4], kein Vorteil nachgewiesen |
| Ablationen LmrAdapt / Razoring | unentschieden bzw. offen |

Die Partien sind Holdout-Daten: nicht für Training, Datenerzeugung oder direktes Tuning verwenden.
