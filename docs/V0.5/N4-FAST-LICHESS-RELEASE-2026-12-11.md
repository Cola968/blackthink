# N4-Fast + N4b: Release-Stand und Lichess-Integration (2026-12-11, Nacht)

## Freigegebenes Artefakt
- Engine: `candidate-v5` (Quelle 3810cd8), statisch gelinkt (clang 23, -O3 -march=znver3 -flto, Stack 16 MiB), importiert nur KERNEL32 + UCRT; sha256 `2916de56...ada25`.
- Netz: **N4b-B1** (Seed 1), sha256 `0f7ad3ea...de2f`, Warmstart aus N4, 6 Epochen, Teacher-Labels (N4, 40k Knoten) auf 1,66 Mio. Positionen.
- Ablage: `lichess/engines/n4b-v5/` mit `blackthink-v11.manifest.json` (Preflight prueft Binary- und Netz-Hash). Preflight bestanden.

## Messungen (intern, claude_draw=False, kein Syzygy, kein Pondering, gepaarte Eroeffnungen)
| Test | Ergebnis |
|---|---|
| Deploy-Artefakt (statisch v5 + B1) vs N4, 3+0.03 | +125.3 Elo [+93.5, +159.3], 120 Paare, H1 akzeptiert |
| v5 + B2 vs N4, 3+0.03 | +115.0 Elo [+86.3, +145.4], 180 Paare, H1 akzeptiert |
| N4b-Kontrollarme (alte Labels) | negativ (siehe N4B-Nachtbericht) |
| Sicherheits-Port vs reines v5 (beide B1), 3+0.03 | -14.5 Elo [-27.4, -1.6], 600 Paare, nicht angenommen |

NPS (bench 8, 1 Thread, idle): v5 ca. 3.38 M; Quality-Linie 0.72 M (LazyLegal=1: 1.19 M). Engine hat keine `Threads`-Option, daher keine 4/8-Thread-Werte; Engine-Syzygy existiert nicht (nur bot-seitig).

## Quality-Safety-Korrekturen
Auf v5 portiert (Patch: `docs/V0.5/patches/v5-safety-port-2026-12-11.patch`): Halfmove-TT-Salt, Rule-50-Horizont in qsearch, Evaluator-Revision, Matt-Root = -VALUE_MATE, Restricted-Root-TT-Schutz, Same-Colour-Bishop-Remis. Tests: 15/15 mit echtem N4 (Standard-v5-Suiten gruen). **Nicht ausgeliefert**, weil der Nicht-Regressions-SPRT -14.5 Elo zeigt. Naechster Schritt: Korrekturen einzeln messen (vermutlich kostet der Rule-50-Zweig in qsearch oder der TT-Salt), nur Elo-neutrale uebernehmen. QMateGuard bleibt aus; TTEval existiert in dieser Linie nicht.
N4b besteht den Fine-70/Zugzwang-Matt-in-16-Test bei 4M Knoten nicht (N4 schon); N4-spezifische Suchstaerke, kein Sicherheitsfehler.

## Lichess
- Live-Konfiguration (`work/lichess-bot/config.yml`, Backup in `config-backups/live-config-before-n4b-20261211.yml`): Engine auf n4b-v5 umgestellt, EvalFile N4b-B1, `Threads` entfernt (Option existiert nicht), Syzygy bot-seitig mit 35 Paaren (max 4 Steine), Concurrency 4, 1 Slot fuer Menschen, Matchmaking an, Bullet bis Classical rated+casual, rating_preference high.
- **Bot nicht gestartet:** der Supervisor verlangt `LICHESS_BOT_TOKEN`; er ist weder in der Umgebung noch in der Config hinterlegt. Start: Variable in der Sitzung setzen und `lichess/start-blackthink.ps1 -BotRoot work/lichess-bot` ausfuehren. Deshalb keine gespielten Partien in dieser Nacht.

## Offen
Token-Start und Beobachtung des ersten Spiels; Einzelmessung der Safety-Fixes; Threads/Lazy SMP, PGO, AVX2-Pruefung; N4b LTC-Bestaetigung; N5.
