# Cause analysis of the confirmed critical errors (pilot, 33 cases)

*Diagnostic only. Reference = Stockfish 19 at equal fixed budget (1M nodes) for the reference move and the engine move; Stockfish is never used for training. Cases come from A11W games (selected because A11W erred => regression to the mean favours any other net).*

## Setup

- engine analysis binary: abl.exe sha256 dea8e20a8f19226b811e96ec86f0cce482fd3c140e4d2597d5f857814fb1e739 (0.6.0 source 81a32c7 + default-off Diag switches, branch claude/n7-ablation)
- nets: a11w dbf0e5be384a, a12c0 5bec482b2f0f, a13c0 134fc41cd658
- Stockfish: 19, sha256 45bc8e496914, 1000000 nodes, Threads 1, Hash 64
- budgets: [25000, 100000, 500000, 2000000] (+5000000 if unsolved); ablation budgets [100000, 500000, 2000000]
- cases: 33
- selfcheck vs pkg-a11w-superseded-af5fc64c: 0 differences in 66 searches (bestmove, score, nodes at 25k and 500k, A11W)
- selfcheck vs pkg-a11w: 0 differences in 66 searches (bestmove, score, nodes at 25k and 500k, A11W)

## Net a11w: per case (ok = reference move or SF loss < 60 cp)

| case | played | SF best | loss (SF 5M) | 25k | 100k | 500k | 2M | 5M | N* | static best/played (cp) | forced best−played @500k / @max | class |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stash-37_R19.2_m25 | b4c3 | d6c5 | 883 | ✗ b4c3 | ✗ b4c3 | ✓ d6c5 | ✓ d6c5 | – | 500000 | 421/40 | +67 / +101 | Suchhorizont/Budget |
| stash-33_R27.2_m29 | g6h5 | e7d7 | 408 | ✓ c8d8 | ✓ c8d8 | ✗ g8g7 | ✓ c8f8 | – | 2000000 | 180/304 | +14 / +0 | SEE-Pruning (Hauptsuche) |
| zangdar-2.30_R1.1_m27 | a5a6 | f2e3 | 393 | ✗ a5a6 | ✗ a5a6 | ✗ a5a6 | ✗ a5a6 | ✗ a5a6 | – | 387/487 | -179 / +0 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R1.1_m104 | b5b6 | c5e4 | 357 | ✗ b5b6 | ✗ b5b6 | ✗ b5b6 | ✗ b5b6 | ✗ b5b6 | – | 357/239 | -361 / -153 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R1.1_m33 | g1e3 | d4e6 | 357 | ✗ g1e3 | ✗ g1e3 | ✗ g1e3 | ✗ g1e3 | ✓ d4e6 | 5000000 | 503/613 | -111 / +16 | Suchhorizont/Budget |
| princhess-0.19.0_R1.1_m41 | g3f5 | g3h5 | 351 | ✗ e5e7 | ✗ e5e7 | ✓ g3h5 | ✓ g3h5 | – | 500000 | 204/229 | +55 / +105 | Suchhorizont/Budget |
| stash-37_R48.2_m28 | d5c4 | f6g4 | 330 | ✗ f5h5 | ✗ d5c4 | ✗ d5c4 | ✗ d5c4 | ✗ d5c4 | – | -7/-60 | +0 / +0 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R1.2_m37 | d7b5 | b7b6 | 319 | ✗ d7b5 | ✓ c8c4 | ✓ c8c4 | ✓ a4a3 | – | 100000 | -239/-80 | -204 / -129 | Suchhorizont/Budget |
| princhess-0.19.0_R2.1_m45 | d4d5 | d3e4 | 319 | ✓ d3e4 | ✗ d4d5 | ✓ d3e4 | ✓ d3e4 | – | 500000 | -73/66 | +62 / +124 | Suchhorizont/Budget |
| stash-37_R48.2_m19 | b4c2 | b4a2 | 256 | ✗ b4c2 | ✗ b4c2 | ✗ f6g4 | ✗ b4c6 | ✗ b4c6 | – | 617/401 | +0 / -60 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R8.1_m48 | f1d2 | a6a7 | 249 | ✗ f1d2 | ✗ f1d2 | ✗ f1d2 | ✓ a6a7 | – | 2000000 | 112/114 | +146 / +236 | TT-Cutoff |
| princhess-0.19.0_R2.2_m49 | g6g5 | a5a3 | 248 | ✗ g6g5 | ✗ g6g5 | ✗ g6g5 | ✓ a5a3 | – | 2000000 | -349/-364 | +15 / +25 | Suchhorizont/Budget |
| zangdar-2.30_R17.1_m24 | d3e5 | d1d2 | 247 | ✓ d1d2 | ✓ d1d2 | ✗ d3e5 | ✗ d3e5 | ✓ d1d2 | 5000000 | 21/27 | +15 / +193 | Suchhorizont/Budget |
| princhess-0.19.0_R1.2_m48 | e8e6 | g4e3 | 237 | ✗ e8e3 | ✗ e8e6 | ✗ e8e6 | ✗ e8e6 | ✗ e8e6 | – | -365/-345 | -19 / +13 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R1.1_m79 | f4e5 | e3e4 | 234 | ✗ f4e5 | ✗ f4e5 | ✗ f4e5 | ✗ f4e5 | ✗ f4e5 | – | 397/343 | -24 / -16 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R17.1_m35 | d3e4 | h1h3 | 230 | ✗ d3e4 | ✗ d3e4 | ✗ d3e4 | ✗ d3e4 | ✗ d3e4 | – | 271/1022 | +0 / +16 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R3.2_m34 | c7e7 | c7c6 | 209 | ✓ c7c6 | ✗ c7e7 | ✗ c7e7 | ✗ c7e7 | ✗ c7e7 | – | 177/183 | -66 / -76 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R3.2_m21 | a8a7 | a8b8 | 207 | ✓ b7b5 | ✓ b7b5 | ✓ b7b5 | ✓ b7b5 | – | 25000 | -49/-27 | +58 / +56 | nicht reproduziert |
| princhess-0.19.0_R128.1_m12 | h4f3 | f2f3 | 189 | ✗ c1f4 | ✗ h4f3 | ✗ h4f3 | ✗ c1f4 | ✗ c1f4 | – | -45/-30 | -89 / -97 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R17.1_m30 | d1e2 | e5g4 | 185 | ✗ d1e2 | ✗ d1e2 | ✗ d1e2 | ✗ d1e2 | ✗ d1e2 | – | 209/267 | -102 / -1 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R2.2_m11 | c8e6 | e8g8 | 182 | ✗ c8e6 | ✗ c8e6 | ✗ c8e6 | ✗ c8e6 | ✓ e8g8 | 5000000 | 52/-46 | -42 / +55 | Suchhorizont/Budget |
| princhess-0.19.0_R3.2_m38 | f6g5 | e4f4 | 153 | ✓ e4f4 | ✓ e4f4 | ✓ e4f4 | ✓ e4f4 | – | 25000 | 52/-155 | +107 / +33 | nicht reproduziert |
| zangdar-2.30_R8.1_m27 | d2f1 | a3a2 | 153 | ✗ d2f1 | ✗ d2f1 | ✗ d2f1 | ✗ d2f1 | ✗ d2f1 | – | 174/162 | -54 / +6 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R3.2_m44 | d8d4 | f5f4 | 152 | ✓ e7f6 | ✗ c6b5 | ✗ d8d4 | ✗ d8d4 | ✓ e7f6 | 5000000 | 247/381 | +0 / -11 | Suchhorizont/Budget |
| princhess-0.19.0_R1.1_m69 | b4b5 | f4e5 | 139 | ✓ a2b2 | ✓ a2b2 | ✓ a2b2 | ✓ a2b2 | – | 25000 | 375/391 | +10 / +27 | nicht reproduziert |
| princhess-0.19.0_R1.1_m32 | g1h1 | g1g6 | 137 | ✗ g1h1 | ✗ g1h1 | ✗ g1h1 | ✗ g1h1 | ✓ g1g6 | 5000000 | 256/67 | -32 / +22 | Suchhorizont/Budget |
| zangdar-2.30_R17.1_m26 | f4h6 | g2f2 | 133 | ✓ a1c1 | ✗ f4h6 | ✗ f4h6 | ✗ f4h6 | ✗ f4h6 | – | 40/573 | +11 / -15 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R14.1_m21 | e2e1 | d2e1 | 130 | ✗ e2e1 | ✗ e2e1 | ✗ e2e1 | ✗ e2e1 | ✗ e2e1 | – | 165/147 | +57 / +45 | ungeklärt: Auswahlproblem |
| stash-33_R9.1_m15 | d3f5 | a1c1 | 126 | ✓ h2h3 | ✓ h2h3 | ✓ h2h4 | ✗ d3f5 | ✗ d3f5 | – | 58/553 | -53 / -21 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R3.2_m26 | d8f8 | a6a5 | 113 | ✗ d8d3 | ✗ d8d3 | ✓ d8g8 | ✓ d8g8 | – | 500000 | 302/209 | +47 / +4 | Suchhorizont/Budget |
| zangdar-2.30_R3.2_m22 | c8d7 | f6d7 | 112 | ✗ c8d7 | ✗ c8d7 | ✗ c8d7 | ✗ c8d7 | ✗ c8d7 | – | -16/50 | -24 / -107 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R3.2_m29 | e4d6 | g6g5 | 108 | ✗ e4f6 | ✓ g6g5 | ✗ e4f6 | ✗ e4d6 | ✗ e4d6 | – | 96/46 | +7 / +31 | ungeklärt: Auswahlproblem |
| princhess-0.19.0_R128.1_m4 | d1d3 | e2e4 | 106 | ✓ e2e4 | ✓ e2e4 | ✓ e2e4 | ✓ e2e4 | – | 25000 | 72/-18 | +94 / +122 | nicht reproduziert |

Classes: NN-Bewertung (tiefenresistent) 14, Suchhorizont/Budget 11, nicht reproduziert 4, ungeklärt: Auswahlproblem 2, SEE-Pruning (Hauptsuche) 1, TT-Cutoff 1

## Net a12c0: per case (ok = reference move or SF loss < 60 cp)

| case | played | SF best | loss (SF 5M) | 25k | 100k | 500k | 2M | 5M | N* | static best/played (cp) | forced best−played @500k / @max | class |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stash-37_R19.2_m25 | b4c3 | d6c5 | 883 | ✗ d7c5 | ✗ d7c5 | ✓ d6c5 | ✓ d6c5 | – | 500000 | 480/73 | +230 / +136 | Suchhorizont/Budget |
| stash-33_R27.2_m29 | g6h5 | e7d7 | 408 | ✗ g6h5 | ✗ g6h5 | ✗ g8g7 | ✗ g6h5 | ✗ g6h5 | – | 155/287 | -27 / +101 | ungeklärt: Auswahlproblem |
| zangdar-2.30_R1.1_m27 | a5a6 | f2e3 | 393 | ✗ a5a6 | ✗ a5a6 | ✗ a5a6 | ✗ a5a6 | ✗ a5a6 | – | 388/478 | -204 / -130 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R1.1_m104 | b5b6 | c5e4 | 357 | ✗ b5b6 | ✗ b5b6 | ✗ b5b6 | ✗ b5b6 | ✗ b5b6 | – | 345/201 | -463 / -305 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R1.1_m33 | g1e3 | d4e6 | 357 | ✗ g1e3 | ✗ g1e3 | ✗ g1e3 | ✗ g1e3 | ✗ g1e3 | – | 506/607 | -143 / +36 | ungeklärt: Auswahlproblem |
| princhess-0.19.0_R1.1_m41 | g3f5 | g3h5 | 351 | ✗ e5e7 | ✗ g3f5 | ✗ g3f5 | ✗ g3f5 | ✓ g3h5 | 5000000 | 207/238 | +53 / +122 | Suchhorizont/Budget |
| stash-37_R48.2_m28 | d5c4 | f6g4 | 330 | ✗ f5h5 | ✗ d5c4 | ✓ f6g4 | ✓ f6g4 | – | 500000 | 70/-53 | +0 / +0 | Suchhorizont/Budget |
| princhess-0.19.0_R1.2_m37 | d7b5 | b7b6 | 319 | ✗ d7b5 | ✓ c8c4 | ✓ c8c4 | ✗ d7h3 | ✗ d7b5 | – | -243/-86 | -121 / -155 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R2.1_m45 | d4d5 | d3e4 | 319 | ✓ d3e4 | ✗ d4d5 | ✓ d3e4 | ✓ d3e4 | – | 500000 | -114/15 | +102 / +119 | Suchhorizont/Budget |
| stash-37_R48.2_m19 | b4c2 | b4a2 | 256 | ✗ b4c2 | ✗ b4c2 | ✗ b4c2 | ✗ b4c2 | ✗ f6g4 | – | 620/400 | -118 / +103 | ungeklärt: Auswahlproblem |
| zangdar-2.30_R8.1_m48 | f1d2 | a6a7 | 249 | ✓ a6a7 | ✗ f1d2 | ✓ a6a7 | ✓ a6a7 | – | 500000 | 96/103 | +193 / +179 | Suchhorizont/Budget |
| princhess-0.19.0_R2.2_m49 | g6g5 | a5a3 | 248 | ✗ g6g5 | ✗ g6g5 | ✓ a5a3 | ✓ a5a3 | – | 500000 | -358/-351 | +45 / +8 | Suchhorizont/Budget |
| zangdar-2.30_R17.1_m24 | d3e5 | d1d2 | 247 | ✓ d1d2 | ✓ d1d2 | ✗ d3e5 | ✓ d1d2 | – | 2000000 | 30/45 | +43 / +200 | Suchhorizont/Budget |
| princhess-0.19.0_R1.2_m48 | e8e6 | g4e3 | 237 | ✗ e8e6 | ✗ e8e6 | ✗ e8e6 | ✗ e8e6 | ✗ e8e6 | – | -411/-355 | -53 / +75 | ungeklärt: Auswahlproblem |
| princhess-0.19.0_R1.1_m79 | f4e5 | e3e4 | 234 | ✗ f4e5 | ✗ f4e5 | ✗ c4d6 | ✓ e3e4 | – | 2000000 | 421/361 | -27 / -13 | Suchhorizont/Budget |
| zangdar-2.30_R17.1_m35 | d3e4 | h1h3 | 230 | ✗ d3e4 | ✗ d3e4 | ✗ d3e4 | ✓ h1h3 | – | 2000000 | 213/979 | -7 / -28 | Suchhorizont/Budget |
| princhess-0.19.0_R3.2_m34 | c7e7 | c7c6 | 209 | ✗ c7e7 | ✗ c7e7 | ✗ c7e7 | ✗ c7e7 | ✗ c7e7 | – | 199/297 | -84 / -96 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R3.2_m21 | a8a7 | a8b8 | 207 | ✓ b7b5 | ✓ b7b5 | ✓ b7b5 | ✓ a8b8 | – | 25000 | -47/-21 | +28 / +77 | nicht reproduziert |
| princhess-0.19.0_R128.1_m12 | h4f3 | f2f3 | 189 | ✗ c1f4 | ✗ c1f4 | ✗ c1f4 | ✗ c1f4 | ✗ h4f3 | – | -24/-28 | -52 / -59 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R17.1_m30 | d1e2 | e5g4 | 185 | ✗ d1e2 | ✗ d1e2 | ✗ d1e2 | ✗ d1e2 | ✗ d1e2 | – | 249/277 | -96 / -37 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R2.2_m11 | c8e6 | e8g8 | 182 | ✓ e8g8 | ✗ c8e6 | ✗ c8e6 | ✓ e8g8 | – | 2000000 | 62/-34 | -8 / +72 | Suchhorizont/Budget |
| princhess-0.19.0_R3.2_m38 | f6g5 | e4f4 | 153 | ✓ e4f4 | ✓ e4f4 | ✓ e4f4 | ✓ e4f4 | – | 25000 | 53/-109 | +86 / +29 | nicht reproduziert |
| zangdar-2.30_R8.1_m27 | d2f1 | a3a2 | 153 | ✗ d2f1 | ✗ h1g1 | ✗ d2f1 | ✗ d2f1 | ✗ d2f1 | – | 204/190 | -46 / +9 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R3.2_m44 | d8d4 | f5f4 | 152 | ✗ d8d4 | ✗ c6b5 | ✗ d8d4 | ✗ d8d4 | ✓ e7f6 | 5000000 | 307/421 | +15 / +6 | Suchhorizont/Budget |
| princhess-0.19.0_R1.1_m69 | b4b5 | f4e5 | 139 | ✓ a2b2 | ✓ a2b2 | ✓ a2b2 | ✓ a2b2 | – | 25000 | 356/365 | -26 / +60 | nicht reproduziert |
| princhess-0.19.0_R1.1_m32 | g1h1 | g1g6 | 137 | ✗ g1h1 | ✗ g1h1 | ✗ g1h1 | ✗ g1h1 | ✓ g1g5 | 5000000 | 191/59 | -4 / +41 | Suchhorizont/Budget |
| zangdar-2.30_R17.1_m26 | f4h6 | g2f2 | 133 | ✗ f4h6 | ✗ f4h6 | ✗ f4h6 | ✗ f4h6 | ✗ f4h6 | – | 55/574 | -46 / -17 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R14.1_m21 | e2e1 | d2e1 | 130 | ✗ e2e1 | ✗ e2e1 | ✗ e2e1 | ✗ e2e1 | ✗ e2e1 | – | 178/150 | +60 / +73 | ungeklärt: Auswahlproblem |
| stash-33_R9.1_m15 | d3f5 | a1c1 | 126 | ✓ h2h3 | ✓ h2h3 | ✓ h2h4 | ✓ h2h4 | – | 25000 | 33/552 | -76 / -32 | nicht reproduziert |
| zangdar-2.30_R3.2_m26 | d8f8 | a6a5 | 113 | ✗ d8d3 | ✗ d8d3 | ✗ d8f8 | ✗ d8h8 | ✓ a6a5 | 5000000 | 293/207 | +5 / +19 | Suchhorizont/Budget |
| zangdar-2.30_R3.2_m22 | c8d7 | f6d7 | 112 | ✗ c8d7 | ✗ c8d7 | ✗ c8d7 | ✗ c8d7 | ✗ c8d7 | – | -22/53 | -9 / -50 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R3.2_m29 | e4d6 | g6g5 | 108 | ✗ h8d8 | ✗ e4d6 | ✗ e4f6 | ✗ e4f6 | ✗ h8g8 | – | 78/78 | +0 / -30 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R128.1_m4 | d1d3 | e2e4 | 106 | ✓ e2e4 | ✓ e2e4 | ✓ e2e4 | ✓ e2e4 | – | 25000 | 74/-14 | +112 / +109 | nicht reproduziert |

Classes: Suchhorizont/Budget 13, NN-Bewertung (tiefenresistent) 10, ungeklärt: Auswahlproblem 5, nicht reproduziert 5

## Net a13c0: per case (ok = reference move or SF loss < 60 cp)

| case | played | SF best | loss (SF 5M) | 25k | 100k | 500k | 2M | 5M | N* | static best/played (cp) | forced best−played @500k / @max | class |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stash-37_R19.2_m25 | b4c3 | d6c5 | 883 | ✗ b4c3 | ✓ d6c5 | ✓ d6c5 | ✓ d6c5 | – | 100000 | 479/43 | +210 / +24 | Suchhorizont/Budget |
| stash-33_R27.2_m29 | g6h5 | e7d7 | 408 | ✗ b6b5 | ✗ g6h5 | ✗ g8g7 | ✗ g8g7 | ✓ e6g7 | 5000000 | 164/288 | +149 / +68 | Suchhorizont/Budget |
| zangdar-2.30_R1.1_m27 | a5a6 | f2e3 | 393 | ✗ a5a6 | ✗ a5a6 | ✗ a5a6 | ✗ a5a6 | ✗ a5a6 | – | 353/434 | -147 / -16 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R1.1_m104 | b5b6 | c5e4 | 357 | ✗ b5b6 | ✗ b5b6 | ✗ b5b6 | ✗ b5b6 | ✗ b5b6 | – | 344/143 | -276 / -108 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R1.1_m33 | g1e3 | d4e6 | 357 | ✗ g1e3 | ✗ g1e3 | ✗ g1e3 | ✗ g1e3 | ✓ d4e6 | 5000000 | 551/573 | -40 / +32 | Suchhorizont/Budget |
| princhess-0.19.0_R1.1_m41 | g3f5 | g3h5 | 351 | ✗ e5h5 | ✗ g3f5 | ✗ g3f5 | ✗ g3f5 | ✗ g3f5 | – | 200/230 | +70 / +77 | ungeklärt: Auswahlproblem |
| stash-37_R48.2_m28 | d5c4 | f6g4 | 330 | ✗ d5c4 | ✗ d5c4 | ✗ d5c4 | ✗ d5c4 | ✗ d5c4 | – | 25/-63 | +0 / +0 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R1.2_m37 | d7b5 | b7b6 | 319 | ✓ c8c4 | ✓ d6e6 | ✓ c8c4 | ✓ c8c4 | – | 25000 | -240/-119 | -132 / -33 | nicht reproduziert |
| princhess-0.19.0_R2.1_m45 | d4d5 | d3e4 | 319 | ✓ d3e4 | ✗ d4d5 | ✗ d4d5 | ✗ d4d5 | ✓ d3e4 | 5000000 | -136/-31 | +46 / -31 | Quiescence-SEE-Filter |
| stash-37_R48.2_m19 | b4c2 | b4a2 | 256 | ✗ b4c6 | ✗ b4c2 | ✗ b4c2 | ✗ b4c2 | ✗ b4c2 | – | 597/414 | -141 / +107 | ungeklärt: Auswahlproblem |
| zangdar-2.30_R8.1_m48 | f1d2 | a6a7 | 249 | ✗ f1d2 | ✗ f1d2 | ✓ a6a7 | ✓ a6a7 | – | 500000 | 104/104 | +208 / +245 | Suchhorizont/Budget |
| princhess-0.19.0_R2.2_m49 | g6g5 | a5a3 | 248 | ✗ g6g5 | ✗ g6g5 | ✗ g6g5 | ✓ a5a3 | – | 2000000 | -338/-341 | +8 / +8 | Suchhorizont/Budget |
| zangdar-2.30_R17.1_m24 | d3e5 | d1d2 | 247 | ✓ d1d2 | ✓ d1d2 | ✗ d3e5 | ✗ d3e5 | ✓ d1d2 | 5000000 | 27/39 | +34 / +211 | Suchhorizont/Budget |
| princhess-0.19.0_R1.2_m48 | e8e6 | g4e3 | 237 | ✗ e8e6 | ✗ e8e6 | ✗ e8e6 | ✗ e8e6 | ✗ e8e6 | – | -418/-365 | +38 / +14 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R1.1_m79 | f4e5 | e3e4 | 234 | ✓ e3e4 | ✓ e3e4 | ✗ f4e5 | ✗ f4e5 | ✗ f4e5 | – | 373/318 | -7 / +52 | ungeklärt: Auswahlproblem |
| zangdar-2.30_R17.1_m35 | d3e4 | h1h3 | 230 | ✗ d3e4 | ✗ d3e4 | ✗ d3e4 | ✓ h1h3 | – | 2000000 | 217/973 | +130 / +72 | Suchhorizont/Budget |
| princhess-0.19.0_R3.2_m34 | c7e7 | c7c6 | 209 | ✗ c7e7 | ✗ c7e7 | ✗ c7e7 | ✗ c7e7 | ✗ c7e7 | – | 285/358 | -34 / -96 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R3.2_m21 | a8a7 | a8b8 | 207 | ✓ b7b5 | ✓ b7b5 | ✓ b7b5 | ✓ a8b8 | – | 25000 | 7/23 | +101 / +82 | nicht reproduziert |
| princhess-0.19.0_R128.1_m12 | h4f3 | f2f3 | 189 | ✗ c1f4 | ✗ c1f4 | ✗ c1f4 | ✗ c1f4 | ✗ c1f4 | – | -47/-43 | -79 / -63 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R17.1_m30 | d1e2 | e5g4 | 185 | ✗ d1e2 | ✗ d1e2 | ✗ d1e2 | ✗ d1e2 | ✗ d1e2 | – | 318/322 | -150 / -66 | NN-Bewertung (tiefenresistent) |
| princhess-0.19.0_R2.2_m11 | c8e6 | e8g8 | 182 | ✓ e8g8 | ✓ e8g8 | ✗ c8e6 | ✓ e8g8 | – | 2000000 | 50/-42 | -2 / +80 | LMR (Reduktion; Move-Ordering nicht trennbar) |
| princhess-0.19.0_R3.2_m38 | f6g5 | e4f4 | 153 | ✓ e4f4 | ✓ e4f4 | ✓ e4f4 | ✓ e4f4 | – | 25000 | 121/28 | +92 / +225 | nicht reproduziert |
| zangdar-2.30_R8.1_m27 | d2f1 | a3a2 | 153 | ✗ g2g3 | ✗ a3a6 | ✗ d2f1 | ✗ d2f1 | ✗ d2f1 | – | 153/174 | +41 / +29 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R3.2_m44 | d8d4 | f5f4 | 152 | ✗ d8d4 | ✗ c6b5 | ✓ e7f6 | ✓ e7f6 | – | 500000 | 246/344 | -35 / -2 | Suchhorizont/Budget |
| princhess-0.19.0_R1.1_m69 | b4b5 | f4e5 | 139 | ✓ a2b2 | ✓ a2b2 | ✓ a2b2 | ✓ a2b2 | – | 25000 | 330/327 | +57 / +60 | nicht reproduziert |
| princhess-0.19.0_R1.1_m32 | g1h1 | g1g6 | 137 | ✗ g1h1 | ✗ g1h1 | ✗ g1h1 | ✓ g1g6 | – | 2000000 | 172/62 | +27 / +48 | Suchhorizont/Budget |
| zangdar-2.30_R17.1_m26 | f4h6 | g2f2 | 133 | ✗ f4h6 | ✗ f4h6 | ✓ a1c1 | ✗ f4h6 | ✗ f4h6 | – | 65/603 | -3 / +29 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R14.1_m21 | e2e1 | d2e1 | 130 | ✗ e2e1 | ✗ e2e1 | ✗ e2e1 | ✗ e2e1 | ✗ e2e1 | – | 189/164 | +63 / +82 | ungeklärt: Auswahlproblem |
| stash-33_R9.1_m15 | d3f5 | a1c1 | 126 | ✓ d1d2 | ✓ d1d2 | ✓ d1e2 | ✓ d1e2 | – | 25000 | 46/546 | +16 / -17 | nicht reproduziert |
| zangdar-2.30_R3.2_m26 | d8f8 | a6a5 | 113 | ✓ a6a5 | ✓ d8g8 | ✓ a6a5 | ✓ d8g8 | – | 25000 | 362/266 | -28 / +2 | nicht reproduziert |
| zangdar-2.30_R3.2_m22 | c8d7 | f6d7 | 112 | ✗ c8d7 | ✓ f6d7 | ✗ c8d7 | ✗ c8d7 | ✗ c8d7 | – | 13/90 | -63 / -79 | NN-Bewertung (tiefenresistent) |
| zangdar-2.30_R3.2_m29 | e4d6 | g6g5 | 108 | ✓ g6g5 | ✓ g6g5 | ✓ g6g5 | ✓ g6g5 | – | 25000 | 103/101 | +0 / -9 | nicht reproduziert |
| princhess-0.19.0_R128.1_m4 | d1d3 | e2e4 | 106 | ✓ e2e4 | ✓ e2e4 | ✓ e2e4 | ✓ e2e4 | – | 25000 | 70/-20 | +82 / +122 | nicht reproduziert |

Classes: NN-Bewertung (tiefenresistent) 10, Suchhorizont/Budget 9, nicht reproduziert 8, ungeklärt: Auswahlproblem 4, Quiescence-SEE-Filter 1, LMR (Reduktion; Move-Ordering nicht trennbar) 1

## Net comparison on the same positions

| net | cases | solved free search @25k | @100k | @500k | @2M | solved at max budget | median N* (solved only) | not reproduced | unresolved (EVAL/SEL/UNK) |
|---|---|---|---|---|---|---|---|---|---|
| a11w | 33 | 11 | 9 | 10 | 12 | 17 | 500000 | 4 | 16 |
| a12c0 | 33 | 9 | 7 | 11 | 14 | 18 | 500000 | 5 | 15 |
| a13c0 | 33 | 12 | 13 | 12 | 15 | 19 | 500000 | 8 | 14 |

## Ablation sensitivity vs control rate (all nets)

fix = default failed at that budget, ablation ok; harm = default ok, ablation not ok (noise level of fixed-node tree changes).

| ablation | fixes | harms | (budget points with default failed / ok) |
|---|---|---|---|
| NMP | 32 | 39 | 228 / 113 |
| LMR | 32 | 31 | 233 / 114 |
| RFP | 24 | 37 | 236 / 112 |
| FUT | 20 | 32 | 234 / 114 |
| SEEP | 22 | 35 | 232 / 114 |
| QSEE | 23 | 33 | 234 / 114 |
| TTCUT | 22 | 33 | 233 / 115 |
| KPG1 | 22 | 40 | 235 / 114 |
| KPG2 | 22 | 38 | 234 / 114 |
| ALL | 33 | 55 | 233 / 114 |

## Method and limits

- Classes are rule-based (classify() in n7_cause_analysis.py) and marked "ungeklärt" when no rule applies; a single-technique class needs that ablation to repair ALL budgets where the default fails.
- Fixed-node ablations change the tree shape; an ablation that repairs a case shows sensitivity, not a proven bug. The harm column above is the noise level.
- Move ordering cannot be switched off on its own: LMR/ordering are reported together. King defence is only tested through the (default-off) king-pressure guards.
- No change was made to Blackthink for any single position; the analysis binary only exposes default-off switches (selfcheck above).
- 33 cases from 20 games: small, non-independent sample; no strength claim.