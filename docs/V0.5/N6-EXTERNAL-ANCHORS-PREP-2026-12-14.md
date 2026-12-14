# N6 external rating anchors — preparation

Date: 2026-12-14 (Europe/Berlin)

Status: source-only opponent shortlist; no binaries downloaded, hashes not yet verified, no games started.

## CCRL 40/15 anchors

CCRL’s 40/15 list describes its testing as 40 moves in 15 minutes on an Intel i7-4770K, with a general opening book and 3–5 piece EGTBs. Those ratings are list-specific anchors; they must not be presented as Blackthink’s official rating or transferred to another time control.

| Role | Exact version on current CCRL 40/15 list | Rating | Games |
|---|---|---:|---:|
| Near-3000 anchor | Godel 7.0 | 3001 | 2018 |
| Mid-3300 anchor | Laser 1.7 | 3337 | 2539 |
| Mid-3300 anchor | Stash 33.0 | 3339 | 690 |
| Upper control | Stockfish 18 | 3649 | 1470 |

Ratings and versions were read from the CCRL 40/15 list/search index dated 2026-12-14. Laser and Stash are useful adjacent anchor points; Stockfish 18 is a stronger tactical/ceiling control outside the target 3000–3400 range.

## Before any match

- Fetch exact CCRL-tested versions from their upstream release pages or CCRL package, then verify the binary hashes and UCI handshake. Do not silently substitute the newest upstream version for a different CCRL-tested version.
- Preserve every binary, license, source URL, version identifier, SHA-256, UCI options, thread count, hash size, Syzygy availability, and opening set in the match manifest.
- Use one active match worker at a time until CPU allocation is explicitly agreed; balanced colors and paired openings; save all PGNs and technical-failure records.
- Report the local result and uncertainty separately from CCRL’s published Elo. CCRL’s 40/15 numbers are comparative anchors only.
- Do not begin external matches until the corrected H512 candidate has passed technical acceptance and CPU is released for the calibration window.

## Sources

- CCRL 40/15 index and rating list, captured 2026-12-14: https://computerchess.org.uk/4040/index.html
- CCRL complete 40/15 list: https://computerchess.org.uk/4040/rating_list_all.html
- Laser upstream releases: https://github.com/jeffreyan11/laser-chess-engine/releases
- Weiss upstream releases for later candidate verification: https://github.com/TerjeKir/weiss/releases