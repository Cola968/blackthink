# Additional independent verification

- 120/120 in-tree WDL integration runs at Threads=4 (60 positions, depth 1 and 3), zero errors. This is a functional smoke test, not a race detector or exhaustive SMP stress test.
- 21/21 terminal precedence cases at Threads=4, including mate at halfmove 100.
- 12/12 no-Fathom manual Linux build smoke checks preserve the previous behavior. SHA256: 155e8008fdfae89f9d45b5d8caf65acd5e02cf586d6736302df9b793e3d152e2.
- 60 generated independent 4–5-piece positions with at least two legal zeroing moves of differing exact WDL, restricting root choices to those moves, 25k node budget. Exact reference from python-chess tablebase. Frozen RC baseline 59/60, optional in-tree WDL 60/60; one saved, zero regressed. See tests/paired_wdl_choice.py and independent-audit/N6-WDL-CHOICE-60.json. This deliberately selected restricted-root test is not a game strength or general blunder-rate estimate.
- Default-off parity remains 504/504. The known seven-piece failure's exact table files were not available, Windows/PGO and full CMake integration, full SMP stress, DTZ/root handling, practical time-controlled matches and sealed holdout remain unverified. Keep disabled by default; no live deployment authorized.
- Separate root challenger and root coverage experiments are archived on chatgpt/n6-independent-verification-20261214. Neither is promoted: each introduces a new serious mistake or an adverse known comparison. No changes to main, live bots or the user's Windows CPU jobs.
