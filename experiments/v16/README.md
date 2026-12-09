# Blackthink V16 — experimental speed and search
2026-12-09; isolated branch; private own N2 only; no N3 file available in this environment. No modification of main, live Lichess process, Windows, or training. The exact original V11 source is now independently published at codex/v11-frozen-source, c75c056f94544a8334d0f404c9c61b213e127593. V16 is NOT that baseline and is not accepted for deployment.

## Three deterministic speed ideas
Base is V11 plus BOTH V14 speed patches (see experiments/v14); all other options zero.
- slider-ray.patch: generate sliding moves via precomputed masks, first occupied square, same direction and square order. Tactical generation skips rays with no enemy.
- check-hint.patch: reuse check status from parent move and legality filters. Null-move and root paths compute actual check status; re-searches reuse known status. Same board, same move order, same search; no pruning change.
- qsearch-terminal.patch: after ray and check patches, avoid redundant stalemate check when legal tactical move list already proves non-terminal; check legality on all stand-pat/TT early return paths; mate priority preserved.
- 10 interleaved repetitions per variant, default options, pinned one core, N2, GCC -O3 -march=x86-64-v3, Linux Xeon. Exact depth-9 and depth-10 benchmark output including node counts/scores/best moves, excluding time/NPS.

| Candidate | NPS depth 9 | NPS depth 10 |
|---|---:|---:|
| V14 speed base | 2,007,306 | 1,969,049 |
| Sliding rays | 2,016,731 (+0.47%) | not retested |
| Check hint | 2,093,532 (+4.30%) | 2,054,399 (+4.33%) |
| Rays+check | 2,091,322 (+4.19%) | not retested |
| Rays+check+qsearch | 2,144,221 (+6.82%) | 1,938,196 (-1.57%) |

Only check hint showed repeatable NPS gains at both depths. But time pilot -21.1 Elo [-74.8,26.4], 80 games, 27/18/28 WDL plus 7 unfinished. No strength promotion. Keep other speed variants separate. No Ryzen speed claim.

## Search candidates
search-options.patch applies on top of check-hint only, not the combined ray or qsearch patches.
- TTCutHist: half-strength quiet history update on valid matching TT fail-high lower/exact bound, no score modifications. Default 0.
- BadCapLMR: reduce late SEE-negative captures by 1 ply when not PV, depth >=4, after first three moves, not in/involving check, not promotions. Full-depth re-search if the reduced search raises alpha. Default 0.
- Same binary A/B for each search candidate; all other options off. Fixed node pilot 12k, separate time runs 3+0.03. 16MB hash, 1 thread, eight pinned workers, paired colors, referee with no score adjudication.

## Verification
Differential: 5,935,744 attack queries, 1,346,767 legal moves, digest 1ac10c5911ee787a. Tactical ordering: 154,978 positions and 574,336 tactical moves. Nine special-case positions (pins, en passant, double check, castling, promotion, mate and stalemate). Dedicated hint test on 155,503 positions, 8,077 check positions, 4,559,259 legal moves: exact full/tactical list, legality existence, state parity. Search, UCI, perft suites passed on check-only and combined qsearch binaries. Default-off V16search depth-8 output identical to check-only. Independently validate all match moves and terminal results with python-chess. All patches git apply --check and exact reconstructed source verified.

## Reproduce
Use V14 archive with frozen V11 snapshot, both V14 speed patches, build_v14.sh, referee, opening file, match_v9.py and match_v9_clock.py; copy this folder's scripts and patches into V14 archive root. Verify N2 SHA256 9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22. Fresh workspace.
```bash
cp -r v14combo v16ray
(cd v16ray && git apply ../patches/slider-ray.patch)
bash build_v14.sh v16ray
cp -r v14combo v16check
(cd v16check && git apply ../patches/check-hint.patch)
bash build_v14.sh v16check
cp -r v16ray v16combo
(cd v16combo && git apply ../patches/check-hint.patch)
bash build_v14.sh v16combo
cp -r v16combo v16q
(cd v16q && git apply ../patches/qsearch-terminal.patch)
bash build_v14.sh v16q
cp -r v16check v16search
(cd v16search && git apply ../patches/search-options.patch)
bash build_v14.sh v16search
python benchmark_v16.py 9 10
python benchmark_v16.py 10 10 base check q
V16_PATHS='{"base":"v14combo/blackthink","speed":"v16check/blackthink"}' python match_v16.py check-clock clock 3000 5000 40 speed
V16_BINARY=v16search/blackthink V16_EXTRA='{"ttcut":{"TTCutHist":1},"badlmr":{"BadCapLMR":1}}' python match_v16.py search-screen nodes 12000 5050 24 ttcut badlmr
V16_BINARY=v16search/blackthink V16_EXTRA='{"badlmr":{"BadCapLMR":1}}' python match_v16.py search-time clock 3000 5100 40 badlmr
V16_BINARY=v16search/blackthink V16_EXTRA='{"badlmr":{"BadCapLMR":1}}' python match_v16.py search-replication clock 3000 5160 40 badlmr
python summarize_v16.py
python pooled_v16.py
```
For a new N3 run verify the owner's local network file hash ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e and use archive runners with explicit BT_NET path. Use fresh openings and independent confirmation. V16 candidate gain cannot be added to the N3 arithmetic estimate or official rating. No formal acceptance or main merge.

## Final search results
| Option | Test | Games | W/D/L | Unfinished | Elo (complete pairs, exploratory 95% CI) |
|---|---|---:|---|---:|---:|
| TTCutHist | 12k nodes | 48 | 12/20/14 | 2 | -23.7 [-114.5,55.7] |
| BadCapLMR | 12k nodes | 48 | 17/14/15 | 2 | +23.7 [-31.7,88.7] |
| BadCapLMR | 3+0.03 first | 80 | 28/31/15 | 6 | +62.0 [-5.1,134.0] |
| BadCapLMR | 3+0.03 new openings | 80 | 35/18/24 | 3 | +47.2 [-18.8,116.9] |

Two time runs pooled: 160 attempted, 151 board-terminal, 9 unfinished, 71 complete pairs; +54.3 Elo [7.3,103.3] exploratory stratified pair bootstrap; all-game score bounds [54.69%,60.31%]. Replication was chosen after initial screen, not formal pre-registered SPRT. Fixed-node results excluded from pooled Elo. All 336 attempted games (316 completed, 20 unfinished) independently verified. No flags.

Recommendation: keep defaults off. BadCapLMR is a priority candidate for same-binary N3 timed test on Ryzen, but don't add +54.3 to N3 projected absolute Elo nor combine with other unaccepted patches. Compare immediately to same V16 search binary with option off, followed by isolated port to frozen V11+N3 and time-matched STC/LTC; all remaining options unchanged. A fixed sample is not a formal SPRT. TTCutHist not recommended.
