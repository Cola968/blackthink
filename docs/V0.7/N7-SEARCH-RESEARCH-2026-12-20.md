# N7 search research checkpoint — 2026-12-20

## Frozen base and scope

- Base: Blackthink 0.6.0 source commit `81a32c7644f8645c295ed02140101537baaea47a` (it is based on the RC2 TT-mate candidate; this branch does not alter the release ref).
- Research branch: `codex/n7-capt-history-order-20261220`.
- Candidate commit: `3baf68d6712ca71c4e1384e5b8271a7ba0e48afa`.
- Net, release artifact, and training pipeline unchanged.
- No build, test, benchmark, match, or engine process was started; no CPU lease was available.

## Implemented isolated candidate

The current `score_moves` computes the Capture History bonus, then replaces the entire score for a negative-SEE capture when BadCaptOrder is enabled. Thus `CaptHist=1` is silently ignored for those captures.

The candidate factors the score composition into a small constexpr helper:
- MVV-LVA stays in the intended stage.
- BadCaptOrder 1 and 2 continue to place losing captures in their respective stages.
- Capture History is retained as a secondary within-stage signal.
- Both controls remain off by default; their disabled/default score is unchanged.

This is a demonstrated source-level interaction, not a measured playing-strength defect. The patch is not promoted or enabled in the release.

## Regression prepared

- `test_search` now calls the actual private `Search::score_moves` through a test-only friend accessor. It checks the negative-SEE capture in all six `CaptHist`/ `BadCaptOrder` combinations, positive and negative history, stage placement, and default-off score parity.
- `test_tt_halfmove` is registered with CMake/CTest. It checks both low-clock bucket directions, positive/negative node-relative mate values, and the 99/100 boundary. It seeds the real TT and directly invokes the non-PV `negamax` path to prove the mate guard blocks or permits cutoffs as intended.
- The CTest runtime PATH includes the TT test for Windows compiler runtimes.

Status: **prepared, not run**. The first lease gate is a clean build and `ctest -R "search|tt_halfmove"`; then verify negative-SEE path reachability and fixed-node default parity. A strength test requires a separate coordinated window. These tests are code additions only and have not yet compiled.

## Search-development priorities

1. **Finish Capture History / BadCaptOrder correctness and one-factor strength test.** This is a concrete overwrite bug; runtime and strength effect remain unknown.
2. **Quiet move ordering under defensive pressure.** Audit actual node allocation, reductions, and re-searches, then test one generic signal; no FEN-specific behavior.
3. **Continuation History.** Prior result was about −2.6 Elo and inconclusive. First inspect its exact update/ordering interactions before any rerun.
4. **Correction History.** Compare existing sources and update eligibility, then instrument signal quality before changing its learning model.
5. **TT eval reuse and NNUE cost.** Profile before changing the TT layout; distinguish NPS from playing strength.
6. **Time management and root effort.** Existing time screens were not favorable; any new trial must use real UCI clocks and fixed overhead.
7. **LMR/pruning and threat handling.** Tune only from trace evidence; retain the current champion while screening.

## Release-blocking TT review (static)

- Current TT stores halfmove context in its entry key and aliases clocks 0–63. The TT mate guard added in `7b4b47f` is a conservative main-search cutoff check: a node-relative mate is rejected when `halfmove + mate_distance >= 100`. The conversion works symmetrically for positive and negative mate scores.
- The guard may conservatively suppress a valid mate cutoff when a pawn/capture resets the clock, or when mate is reached exactly at 100; this is a possible performance cost, not a false score.
- `tests/test_tt_halfmove.cpp` is not registered in `CMakeLists.txt`, and its unit assertions do not exercise the actual negamax TT-cutoff site. The claimed Claude test result is not independently reproduced here.
- No runtime correctness or speed conclusion is claimed. A run still needs a lease and a reproducible CTest/search-level regression.



## 2026-12-20 12:05 MEZ – Testvorbereitung aktualisiert

Der ältere Abschnitt „Release-blocking TT review“ oben dokumentiert den Stand vor der heutigen Integration und ist hiermit als überholt markiert. Im aktuellen Branch-HEAD `codex/n7-capt-history-order-20261220` (commit `a4904531fdebf821734dcc1b37b42e79ba93d4d1`) sind inzwischen:

- `tests/test_tt_halfmove.cpp` im CMake/CTest registriert und in die Windows-Test-PATH-Eigenschaft aufgenommen.
- Der TT-Test mit einem gezielt gespeicherten Eintrag, der den echten nicht-PV-`Search::negamax`-Pfad erreicht. Fälle umfassen beide Clock-Aliasrichtungen 0↔63, positive und negative Mate-Scores, unterschiedliche Ply-Normalisierung sowie 94/95-Halbzüge und den Grenzfall 99/100.
- Der Capture-History-Test ruft die echte private `Search::score_moves`-Methode über einen schmalen Friend-Accessor auf. Er prüft für `BadCaptOrder=0,1,2` × `CaptHist=0,1` einen negativen-SEE-Schlag, History ± Werte, Stufenzuordnung und Default-off-Parität.
- CTest-Auswahl ist `ctest -R "search|tt_halfmove"`; Build und Test bleiben **NOT RUN** mangels bestätigter CPU-Lease. Codepfade und Testasserts sind statisch geprüft, nicht kompiliert.

Die GitHub-Issue-Kommentare enthalten beim letzten Check keine Claude-Leasebestätigung. Deshalb bleibt die Anfrage `CODEX-N7-20261220-1200-SEARCH-REGRESSIONS` **REQUESTED**, nicht GRANTED. Die 0.6.0-Referenz und Release-Binary wurden nicht verändert.
