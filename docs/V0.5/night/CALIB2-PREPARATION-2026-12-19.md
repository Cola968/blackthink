# Second calibration (blitz references): preparation, status 2026-12-19 ~23:40 — NOT STARTABLE with verified data

Source read (web, official): computerchess.org.uk/ccrl/404/rating_list_all.html, list dated 2026-12-12, "Equivalent to 2'+1" on i7-4770K" (CCRL Blitz). Unsuffixed rows treated as 1 CPU (header not read).
"verbatim" = row read in page text; "summary" = taken from tool summary, NOT verified.

| Engine | CCRL Blitz | status | local binary |
|---|---|---|---|
| Stash 33.0 | 3273 +/-14, 1374 g | verbatim | yes (night run opponent 1) |
| Stash 30.0 | 3153 +/-16, 953 g | summary | yes (opponent 3) |
| Stash 37.0 | 3419 +/-11, 2455 g | summary; ABOVE the 2950-3400 band | yes (opponent 2) |
| Stash 25.0 / 20 / 21 | not found in the text read | - | yes (25 = opponent 4) |
| Koivisto 8.0 | 3592 +/-10 (1CPU), summary; ABOVE band | summary | yes (opponent 5) |

Consequences: (1) the running 500-game night run uses opponents of which only Stash 33 has a verbatim blitz value inside the band; Stash 37 and Koivisto 8.0 are outside the requested band, Stash 25 has no value found. The run is unchanged as ordered; its evaluation will use only verified rows, rest reported without Elo conversion.
(2) Second measurement: independent engines with verified blitz rating 2950-3400 and exact versions exist on the list (e.g. Zangdar 2.30 3288, Drofa 4.1.0 3287, Princhess 0.19.0 3285, Black Marlin 5.0 3283, Cadie 2.1 3283, Alexandria 3.0 3279, Nalwald 18 3275 — verbatim rows), but NO binary of them is on this machine. Obtaining them = downloading third-party executables (not authorised; licence/source/hash verification and independence (lineage) not checked). Therefore no auto-start. No substitute values are used.
(3) 40/15 and blitz values are kept separate (Stash table 40/15 in StashStrength.md is a different list).
Open owner decision: permit downloading five specific engine releases from their official project pages (hash recorded, scanned for lineage) — then a 1000-game plan (200 games/engine, concurrency 2, 10+0.1, night limits, stop 08:40) can start after the first run. Time-control caveat: CCRL blitz is 2'+1" equivalent, ours 10+0.1 — a systematic offset source to be reported, not corrected.

## Re-verification 2026-12-20 ~02:05 (second full verbatim read, official page)
Page: computerchess.org.uk/ccrl/404/rating_list_all.html, "December 12, 2026", 2'239'025 games, "Ponder off, General book up to 12 moves, up to 6 piece EGTB", "Time control: Equivalent to 2'+1" on an Intel i7-4770K". No statement on CPU-less names being 1 CPU (assumption); "+/-" confidence level NOT stated on page (our 95 % reading is an assumption).
Verbatim rows (rating +/- games): Zangdar 2.30 3288 ±16 (1019); Drofa 4.1.0 3287 ±10 (3110); Princhess 0.19.0 3285 ±14 (1245); Black Marlin 5.0 3283 ±14 (1257); Cadie 2.1 3283 ±11 (2298); Stash 33.0 3273 ±14 (1374); Stash 30.0 3153 ±16 (953); Stash 37.0 3419 ±11 (2455, outside band); Koivisto 8.0 3592 ±10 (2789, 1 CPU; outside band) / 8CPU 3668 ±16; Nalwald 18 3275 ±12 (1794). Stash 20/21/25: not found (unread tail only).
The earlier "summary only" flags for Stash 30/37/Koivisto are superseded.
