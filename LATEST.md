# Latest results / Neueste Ergebnisse

This file is the entry point for the newest measurements. The results are NOT on `main`.

## 2026-12-26 morning

- Report: branch claude/research-nnue-20261223, docs/research/GEN17-MORGENBERICHT-20261226.md. No candidate confirmed stronger; Gen13 and MAX-A2 remain the reference.
- LmrCutoffCnt NOT confirmed at 10+0.1 (+2.0 [-5.7, +9.8], 1200 pairs).
- LmrTTNoisy passed the 30k-node screen (+10.1 [+1.9, +18.3]) but was NOT confirmed at 10+0.1 (+5.1 [-2.5, +12.6], 1200 pairs). NodeTM end test finished: +3.9 [-0.2, +8.1], 3850 pairs at 10+0.1, NOT confirmed; stays off, only noted for a later local check.
- Owner stop since 2026-12-26 (issue #57, 8089969450 / 8090334067 / 8091518464): no new experiments, training, benchmarks, patches or merges; read-only audit only. Exception ordered by the owner in chat on 2026-12-26: HistPruneSafe (default 0, branch claude/search-histprune-safe-20261226, 6134f14e) vs MAX-A2, 3000 pairs at 10+0.1, started 15:50 UTC, plan in docs/research/HISTPRUNE-SAFE-20261226.md. Nothing else is running.
- Audit: branch claude/research-nnue-20261223, docs/research/audit-20261226/ (AUDIT-CLAUDE.md, LOCAL-VS-CLOUD.md). GEN17 labels from own_label.py lost game history, castling rights, en passant and the halfmove clock; HistPrune has no gives-check/mate guard (active in MAX-A2, effect unmeasured).

## 2026-12-25 GEN17 (branch claude/research-nnue-20261223, docs/research/GEN17-MORGENBERICHT-20261225.md)

- No net is confirmed stronger than Gen13. deep80 screen (+16) was NOT confirmed (-6.5 [-16.3, +3.3]).
- Root cause found: search-score labels carry a side-to-move offset (+28.5 cp) and scale (1.134) against Gen13 static; Gen13 with only +25.6 cp added loses about 26 Elo (screen). Normalise labels (s-28.5)/1.134 before training.
- Short low-LR fine-tunes changed no quantised weights except some biases: check the share of changed integers before any match.
- NodeTM=1: +10.6 [+2.0, +19.3] at 4+0.04; independent 10+0.1 run +5.5 [-5.1, +16.1], criterion (interval above zero) NOT met. Not adopted.
- Search screens night14/15 (ProbCut, LowPlyHist, ContHist4, LmrCut, NMPEvalR): no confirmed gain. Running 2026-12-25/26: preregistered NodeTM end test (3850 pairs, 10+0.1) and a time-control confirmation of LmrCutoffCnt (branch claude/search-agent-20261225; screen +22.3 [+13.2, +31.5] at fixed nodes, default options only).

## PAUSED since 2026-12-23 about 12:30 (continues in about 5 days)

- State and resume steps: branch `claude/n6-nnue-repair`, `docs/coordination/RESUME-20261223.md` (commit `d7a15bb0`)
- DataForge B vs A (fixed 25k, 2000 games): +1.9 Elo [-8.2, +12.0], no advantage shown. C interrupted, D not started.
- H768 best vs H512 best (fixed 25k, 2000 games): -3.1 Elo [-13.1, +6.8]; H768 about 6.6 % slower.
- Label pilot (error vs 200k-node search): stored 2.5k labels 0.00318, 10k 0.00202, 40k 0.00089. Not playing strength.
- No Elo gain from the work of 2026-12-23 is demonstrated.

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
