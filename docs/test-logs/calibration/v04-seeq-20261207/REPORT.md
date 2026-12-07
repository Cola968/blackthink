# Blackthink V0.4-seeq — initial self-measured CCRL-Blitz-anchored estimate

2026-12-07. Frozen candidate `8b3ed66a83bcc50960bb40589b2a62865c8a02c1`, bench 5 = 55472 nodes. This is not final V0.4 or an independently accepted release.

**1908.4 Elo**, 95% paired bootstrap interval **[1802.0, 1994.7]**, 100 games (50 complete colour pairs), fixed sample, no early stopping. This is an experimental estimate projected onto the CCRL Blitz anchors; not an official CCRL rating. The time control and hardware differ from CCRL's 2m+1s i7-4770K normalized conditions; that systematic mismatch is not included in the interval.

| Reference | CCRL anchor | Games | W/D/L | Score |
|---|---:|---:|---:|---:|
| BadChessEngine 0.4.4 | 1927 | 20 | 3/7/10 | 32.5% |
| Zugblitz 1.3.2 | 2182 | 20 | 2/9/9 | 32.5% |
| Robocide 0.4 | 2180 | 20 | 2/2/16 | 15.0% |
| SpaceDog 0.97.7 | 2180 | 20 | 1/3/16 | 12.5% |
| Cinnamon 2.4 | 2324 | 20 | 2/2/16 | 15.0% |
| Total | — | 100 | 10/23/67 | 21.5% |

No time forfeits on either side; no invalid moves, missing games, or duplicate colour pairs. Independent PGN/JSON audit PASS. Re-running the identical gauntlet command completed without playing additional games (100 already recorded); hashes unchanged. Seven calibration regression tests PASS.

Conditions: Linux x86-64, AMD EPYC 9V45 CPU VM; GCC 14.2.0; Blackthink compiled with g++ -O3 -DNDEBUG -std=c++20 -pthread; CPU-only, one search thread, hash 16 MB where supported, no opening book or pondering. Bedenkzeit 5+0.05, concurrency 5. Ten unique opening lines, each played with both colours vs each reference; disjoint from pilot's two lines, shuffled with seed 20261207. Reference binaries built from exact upstream commits; metadata and SHA256 in docs/calibration/reference_pool.json. Pilot Pulse forfeits excluded before the independent fixed-sample run; all 100 main results were retained.

Anchor source: https://computerchess.org.uk/404/ (2026-12-05). Method: logistic expected-score fit across five anchored engines, 10000 paired-opening bootstrap replicates with shared opening indices across opponents and reference rating uncertainties, seed 20261207.

Next: longer 10+0.1 and ultimately 120+1 time controls with independently verified hardware scaling; at least 300 games/version, same reference pool and opening file for V0.2, V0.3, and latest V0.4 candidates. Do not add relative SPRT gains to this figure.
