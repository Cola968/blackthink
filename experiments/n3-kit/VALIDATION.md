Validation 2026-12-09 (Linux, own N2 only)
- V11 source manifest: all 24 files matched SHA256.
- Deterministically regenerated 5200 openings: SHA256 8ff3101663073c6e43e9e66c7fe9ca4720f2862b7b907307954e08ec29c33af7.
- Rebuilt v15order and v16search; compiled engine SHA256 b041e33de4f86aeee4901fbf0d0ea34c0780827843f19dc40eda858c18ec3d7b and 70b8478e23bbf687e7c91d3d940c9178114a742085bdf8644c3a22fe0a35ad6a.
- Smoke: 2+2 games, all four board-terminal and independently checked against python-chess. PGN exporter exercised. Wrong-network hash rejected before games. These are functionality tests ONLY, no Elo claims.
- All 26 kit files published and matched local Git blob hashes. N3 net is absent in this environment; no N3 match or EAS run performed.
