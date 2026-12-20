# Blunder audit (20 games, 3202 moves, SF fixed 1000000 nodes/position)

## By mover (BT = Blackthink)
| group | moves | games | mean cp loss | median | errors>=60cp /1000 moves (not already lost) | decisive (>=100cp, undecided) /100 games | 0-10 | 10-30 | 30-60 | 60-100 | 100-200 | >200 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Blackthink | 1601 | 20 | 45.2 | 0.0 | 45.6 | 185.0 | 1106 | 221 | 104 | 59 | 56 | 55 |
| opponents | 1601 | 20 | 41.2 | 0.0 | 64.3 | 205.0 | 1134 | 208 | 106 | 52 | 59 | 42 |

## By engine (Blackthink moves | opponent moves)
| group | moves | games | mean cp loss | median | errors>=60cp /1000 moves (not already lost) | decisive (>=100cp, undecided) /100 games | 0-10 | 10-30 | 30-60 | 60-100 | 100-200 | >200 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| princhess-0.19.0 BT | 781 | 8 | 47.3 | 0.0 | 33.3 | 187.5 | 521 | 121 | 50 | 36 | 29 | 24 |
| princhess-0.19.0 opp | 780 | 8 | 38.2 | 0.0 | 76.9 | 262.5 | 553 | 110 | 54 | 21 | 26 | 16 |
| stash-33 BT | 75 | 2 | 33.4 | 1.0 | 40.0 | 100.0 | 50 | 13 | 2 | 3 | 3 | 4 |
| stash-33 opp | 75 | 2 | 52.9 | 0.0 | 80.0 | 50.0 | 53 | 10 | 5 | 4 | 0 | 3 |
| stash-37 BT | 217 | 4 | 52.6 | 0.0 | 36.9 | 100.0 | 160 | 23 | 13 | 4 | 6 | 11 |
| stash-37 opp | 218 | 4 | 22.7 | 0.0 | 27.5 | 75.0 | 163 | 28 | 12 | 5 | 5 | 5 |
| zangdar-2.30 BT | 528 | 6 | 40.8 | 0.0 | 68.2 | 266.7 | 375 | 64 | 39 | 16 | 18 | 16 |
| zangdar-2.30 opp | 528 | 6 | 51.8 | 1.0 | 58.7 | 266.7 | 365 | 60 | 35 | 22 | 28 | 18 |

## Blackthink by phase
| group | moves | games | mean cp loss | median | errors>=60cp /1000 moves (not already lost) | decisive (>=100cp, undecided) /100 games | 0-10 | 10-30 | 30-60 | 60-100 | 100-200 | >200 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| endgame | 676 | 13 | 63.9 | 0.0 | 28.1 | 38.5 | 491 | 75 | 35 | 26 | 18 | 31 |
| middlegame | 497 | 19 | 44.0 | 0.0 | 70.4 | 110.5 | 343 | 58 | 28 | 20 | 27 | 21 |
| opening | 428 | 20 | 16.9 | 3.0 | 44.4 | 55.0 | 272 | 88 | 41 | 13 | 11 | 3 |

## Blackthink by mat
| group | moves | games | mean cp loss | median | errors>=60cp /1000 moves (not already lost) | decisive (>=100cp, undecided) /100 games | 0-10 | 10-30 | 30-60 | 60-100 | 100-200 | >200 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| down | 444 | 20 | 90.5 | 0.0 | 9.0 | 10.0 | 299 | 48 | 23 | 25 | 20 | 29 |
| equal | 1041 | 20 | 20.2 | 1.0 | 55.7 | 170.0 | 713 | 168 | 78 | 32 | 33 | 17 |
| up | 116 | 11 | 95.6 | 0.0 | 94.8 | 9.1 | 94 | 5 | 3 | 2 | 3 | 9 |

## Blackthink by colour
| group | moves | games | mean cp loss | median | errors>=60cp /1000 moves (not already lost) | decisive (>=100cp, undecided) /100 games | 0-10 | 10-30 | 30-60 | 60-100 | 100-200 | >200 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| white | 866 | 11 | 35.7 | 0.0 | 46.2 | 181.8 | 617 | 118 | 58 | 26 | 22 | 25 |
| black | 735 | 9 | 56.4 | 1.0 | 44.9 | 188.9 | 489 | 103 | 46 | 33 | 34 | 30 |

Blackthink moves that gave up a forced mate for the mover (best had mate, played not): 5; moves that allowed a forced mate against Blackthink (not already mated): 15 (single-budget results, unconfirmed)

## Critical Blackthink moves (loss >= 100 cp at base budget, position not decided): 37; confirmed (>= 100 cp at 5000000 nodes): 33

| game | move | stm | played | SF best (recheck) | loss base | loss recheck | WDL before (W/D/L per mille, mover) | WDL after | FEN |
|---|---|---|---|---|---|---|---|---|---|
| stash-37 R19.2 | 25 | b | Qc3 (b4c3) | d6c5 | 802 | 883 | [6, 986, 8] | [0, 0, 1000] | `1r3r1k/3n1p2/p1bp2p1/2N3RB/1qPpP3/3P2QP/6P1/R5K1 b - - 3 25` |
| stash-33 R27.2 | 29 | b | gxh5 (g6h5) | e7d7 | 339 | 408 | [6, 988, 6] | [0, 0, 1000] | `2r3k1/p3qp2/1p2n1p1/2p1P1pP/2N5/1P1rP3/P6Q/2R2RK1 b - - 0 29` |
| zangdar-2.30 R1.1 | 27 | w | a6 (a5a6) | f2e3 | 343 | 393 | [6, 987, 7] | [0, 0, 1000] | `3r1r1k/3qp3/6pp/PNB1b2n/1PB1p2P/5PP1/4PQK1/1R6 w - - 1 27` |
| princhess-0.19.0 R1.1 | 104 | w | b6 (b5b6) | c5e4 | 430 | 357 | [1000, 0, 0] | [4, 992, 4] | `2k5/B7/8/pPN5/2p5/K1P5/2r5/8 w - - 7 104` |
| zangdar-2.30 R1.1 | 33 | w | Qxe3 (g1e3) | d4e6 | 313 | 357 | [6, 988, 6] | [0, 0, 1000] | `3r1r2/P2qp2k/3b2pp/2B4n/1PBN3P/4pP2/4P1K1/1R4Q1 w - - 2 33` |
| princhess-0.19.0 R1.1 | 41 | w | Nf5 (g3f5) | g3h5 | 321 | 351 | [1000, 0, 0] | [440, 560, 0] | `5r2/p1k5/1pp5/3pR3/1P1B4/P3P1N1/2P1K3/6r1 w - - 5 41` |
| stash-37 R48.2 | 28 | b | dxc4 (d5c4) | f6g4 | 264 | 330 | [6, 988, 6] | [0, 0, 1000] | `1k2r3/pp6/5n1p/P1bppq1P/2P2P2/2NP2p1/1BQ3K1/R3R3 b - - 1 28` |
| princhess-0.19.0 R1.2 | 37 | b | Bxb5 (d7b5) | b7b6 | 395 | 319 | [0, 1, 999] | [0, 0, 1000] | `2r3k1/1p1bn2p/3q2pP/1P1p2P1/pP6/5QN1/1BP5/1K1R4 b - - 4 37` |
| princhess-0.19.0 R2.1 | 45 | w | d5 (d4d5) | d3e4 | 242 | 319 | [4, 990, 6] | [0, 0, 1000] | `4Bbk1/5p2/4p2p/p3PnpP/Pp1P4/3Q2P1/q4PK1/2B5 w - - 19 45` |
| stash-37 R48.2 | 19 | b | Nxc2 (b4c2) | b4a2 | 190 | 256 | [952, 48, 0] | [0, 628, 372] | `1k2rr2/pp1q4/3b1n1p/P1pppPpP/1n4P1/1P1P4/NBP2P2/R2QRNK1 b - - 8 19` |
| zangdar-2.30 R8.1 | 48 | w | Nd2 (f1d2) | a6a7 | 204 | 249 | [5, 990, 5] | [0, 0, 1000] | `3r2k1/p7/R2p4/2pPq1pp/Q4p1n/2P4P/5PP1/5NK1 w - - 14 48` |
| princhess-0.19.0 R2.2 | 49 | b | g5 (g6g5) | a5a3 | 252 | 248 | [0, 438, 562] | [0, 0, 1000] | `8/8/2R1pkp1/r6p/3pB2P/5KP1/8/8 b - - 3 49` |
| zangdar-2.30 R17.1 | 24 | w | Ne5 (d3e5) | d1d2 | 267 | 247 | [1000, 0, 0] | [1000, 0, 0] | `r1q1r1k1/5pb1/1p2pn1n/p1pp1p2/3P1B2/2PN1PPB/PP4K1/R2Q3R w - - 0 24` |
| princhess-0.19.0 R1.2 | 48 | b | Re6 (e8e6) | g4e3 | 148 | 237 | [0, 654, 346] | [0, 0, 1000] | `4rk2/2R2b2/5Pp1/8/pP4n1/2B3N1/1KP5/8 b - - 4 48` |
| princhess-0.19.0 R1.1 | 79 | w | Be5 (f4e5) | e3e4 | 215 | 234 | [1000, 0, 0] | [691, 309, 0] | `8/pk6/1p6/1Pp5/P1Np1B2/4P3/1KP5/3r4 w - - 6 79` |
| zangdar-2.30 R17.1 | 35 | w | Bxe4 (d3e4) | h1h3 | 188 | 230 | [1000, 0, 0] | [983, 17, 0] | `2r2k2/2r2Pq1/1p6/p2pP3/4n3/3B2P1/PP2Q1K1/R6R w - - 1 35` |
| princhess-0.19.0 R3.2 | 34 | b | Re7 (c7e7) | c7c6 | 186 | 209 | [0, 410, 590] | [0, 0, 1000] | `8/2r2npp/pB3p2/Pp6/1Pk1NPPP/8/1b6/3R1K2 b - - 2 34` |
| zangdar-2.30 R3.2 | 21 | b | Ra7 (a8a7) | a8b8 | 167 | 207 | [994, 6, 0] | [4, 988, 8] | `r1b4r/1p1nk3/p3pnpp/2N1pp2/NP6/3R3P/P1P1BPP1/2KR4 b - - 3 21` |
| princhess-0.19.0 R128.1 | 12 | w | Nf3 (h4f3) | f2f3 | 130 | 189 | [0, 537, 463] | [0, 0, 1000] | `r3kb1r/2p1pp1p/ppn2np1/3p4/N2P3N/6Pq/PPP1PP1P/R1BQ1RK1 w kq - 0 12` |
| zangdar-2.30 R17.1 | 30 | w | Qe2 (d1e2) | e5g4 | 122 | 185 | [1000, 0, 0] | [997, 3, 0] | `2r2qk1/2r2p2/1p2pn1b/p2pN3/3P1P2/3B2P1/PP4K1/R2Q3R w - - 1 30` |
| princhess-0.19.0 R2.2 | 11 | b | Be6 (c8e6) | e8g8 | 162 | 182 | [2, 954, 44] | [0, 6, 994] | `r1bqk2r/1p2ppbp/p4np1/4B3/2Np4/6P1/PP2PPBP/R2Q1RK1 b kq - 0 11` |
| princhess-0.19.0 R3.2 | 38 | b | fxg5 (f6g5) | e4f4 | 126 | 153 | [0, 15, 985] | [0, 0, 1000] | `8/2N3pp/1B3p2/Pp3nP1/1Pk1rP1P/8/1b6/3R1K2 b - - 2 38` |
| zangdar-2.30 R8.1 | 27 | w | Nf1 (d2f1) | a3a2 | 108 | 153 | [2, 952, 46] | [0, 18, 982] | `1r2r1k1/p3q2p/1n1p1pp1/2pP1b2/2P4n/R1P4P/3NBPP1/2BQR2K w - - 1 27` |
| zangdar-2.30 R3.2 | 44 | b | Rd4 (d8d4) | f5f4 | 143 | 152 | [1000, 0, 0] | [992, 8, 0] | `3r4/1p2k3/p1b3p1/P1P1pp1p/1PB1p2P/2K3P1/5P2/4R3 b - - 5 44` |
| princhess-0.19.0 R1.1 | 69 | w | b5 (b4b5) | f4e5 | 108 | 139 | [999, 1, 0] | [378, 622, 0] | `8/pk6/1pp5/3p4/PP3B2/3NP3/K1P5/7r w - - 11 69` |
| princhess-0.19.0 R1.1 | 32 | w | Rh1 (g1h1) | g1g6 | 107 | 137 | [1000, 0, 0] | [995, 5, 0] | `r3r3/pp6/2p1k2N/3p3p/8/PP2P3/1BPK4/6R1 w - - 3 32` |
| zangdar-2.30 R17.1 | 26 | w | Bxh6 (f4h6) | g2f2 | 113 | 133 | [1000, 0, 0] | [992, 8, 0] | `r1q3k1/4rpb1/1p2pn1n/p2pNp2/3P1B2/5PPB/PP4K1/R2Q3R w - - 1 26` |
| zangdar-2.30 R14.1 | 21 | w | Qe1 (e2e1) | d2e1 | 137 | 130 | [935, 65, 0] | [31, 966, 3] | `5rk1/1p1n2p1/2ppp1rp/p1b1p3/PP2P2q/2PP1PNP/R2BQ1PK/5R2 w - - 1 21` |
| stash-33 R9.1 | 15 | w | Bxf5 (d3f5) | a1c1 | 108 | 126 | [954, 46, 0] | [96, 902, 2] | `r2r2k1/1pqbbpp1/p1n1p2p/3pPn2/PP3B2/2PB1N2/2N2PPP/R2QR1K1 w - - 6 15` |
| zangdar-2.30 R3.2 | 26 | b | Rf8 (d8f8) | a6a5 | 116 | 113 | [110, 890, 0] | [0, 927, 73] | `3r4/rp2k3/pNb1p1pp/4pp2/PPP1n3/3R3P/4BPP1/2K2R2 b - - 0 26` |
| zangdar-2.30 R3.2 | 22 | b | Bxd7 (c8d7) | f6d7 | 117 | 112 | [708, 292, 0] | [6, 990, 4] | `2b4r/rp1Nk3/p3pnpp/4pp2/NP6/3R3P/P1P1BPP1/2KR4 b - - 0 22` |
| zangdar-2.30 R3.2 | 29 | b | Nd6 (e4d6) | g6g5 | 174 | 108 | [0, 948, 52] | [0, 56, 944] | `7r/rp2k3/pNb1p1p1/P3pp1p/1PP1n2P/3R2P1/4BP2/2K2R2 b - - 0 29` |
| princhess-0.19.0 R128.1 | 4 | w | Qd3 (d1d3) | e2e4 | 106 | 106 | [385, 614, 1] | [9, 954, 37] | `rnbqkbnr/1pp1pp1p/p5p1/3p4/3P4/2N2N2/PPP1PPPP/R1BQKB1R w KQkq - 0 4` |
| princhess-0.19.0 R2.2 | 24 | b | R8d7 (d8d7) | g8g7 | 134 | 94 | [0, 10, 990] | [0, 0, 1000] | `3r2k1/1q2pp2/p2rn1p1/Q6p/1PRp3P/3B2P1/P3PP2/2R3K1 b - - 0 24` |
| zangdar-2.30 R2.1 | 43 | w | Rb1 (c1b1) | c4a5 | 100 | 74 | [1000, 0, 0] | [1000, 0, 0] | `8/r7/1Np2bkp/2P1p1p1/PPNnP3/3rB2P/5PPK/2R5 w - - 1 43` |
| zangdar-2.30 R1.1 | 26 | w | a5 (a4a5) | f2e3 | 123 | 69 | [40, 959, 1] | [1, 967, 32] | `3r1r1k/3qp1b1/6pp/1NB4n/PPB1p2P/5PP1/4PQK1/1R6 w - - 1 26` |
| stash-37 R4.2 | 40 | b | Kg7 (h6g7) | h6g7 | 117 | 30 | [1000, 0, 0] | [1000, 0, 0] | `1r5r/4q3/3p2pk/1p2n3/1P2Pp2/1BR2P2/7Q/3R2K1 b - - 4 40` |

## Named games: largest Blackthink evaluation drops (base budget, unconfirmed unless listed above)

- **princhess-0.19.0:128.1** (result 0-1, Blackthink white):
  - move 23 Nxe5 (best f3g5): loss 2309 cp (-785 -> -3094), win-prob 0.0 -> 0.0; FEN `3r1rk1/2p2p2/pp4p1/4n3/2P5/P1N2NPq/1P2PP2/R4RK1 w - - 0 23`
  - move 18 a3 (best f1d1): loss 206 cp (-278 -> -484), win-prob 0.0 -> 0.0; FEN `r4rk1/2p2p1p/pp4p1/3Qb3/N5n1/2P2NPq/PP2PP1P/R4RK1 w - - 0 18`
  - move 12 Nf3 (best f2f3): loss 130 cp (-106 -> -236), win-prob 0.215 -> 0.002; FEN `r3kb1r/2p1pp1p/ppn2np1/3p4/N2P3N/6Pq/PPP1PP1P/R1BQ1RK1 w kq - 0 12`
  - move 14 c3 (best e2e3): loss 113 cp (-245 -> -358), win-prob 0.001 -> 0.0; FEN `r3k2r/2p1ppbp/ppn3p1/3p4/N2P1Bn1/5NPq/PPP1PP1P/R2Q1RK1 w kq - 4 14`
- **princhess-0.19.0:24.1** (result 1-0, Blackthink white):
  - move 3 Qc2 (best b1c3): loss 28 cp (25 -> -3), win-prob 0.52 -> 0.498; FEN `rnbqkbnr/ppp2ppp/4p3/3p4/2PP4/8/PP2PPPP/RNBQKBNR w KQkq - 0 3`
  - move 4 e3 (best c4d5): loss 20 cp (21 -> 1), win-prob 0.517 -> 0.5; FEN `rnbqkbnr/1pp2ppp/p3p3/3p4/2PP4/8/PPQ1PPPP/RNB1KBNR w KQkq - 0 4`
  - move 12 Nfg5 (best e4f6): loss 20 cp (12 -> -8), win-prob 0.507 -> 0.495; FEN `rnb2rk1/1pq1bppp/p3pn2/8/2B1N3/4BN2/PPQ2PPP/R2R2K1 w - - 7 12`
  - move 13 Rxd5 (best d1d5): loss 15 cp (665 -> 650), win-prob 1.0 -> 1.0; FEN `rnb2rk1/1pq1bppp/p3p3/3n2N1/2B1N3/4B3/PPQ2PPP/R2R2K1 w - - 9 13`
- **stash-37:19.2** (result 1-0, Blackthink black):
  - move 28 Nf6 (best f8f7): loss 2211 cp (-881 -> -3092), win-prob 0.0 -> 0.0; FEN `1r3r1k/3n4/p1bp2R1/2N5/2PpP3/3P2QP/6PK/q7 b - - 0 28`
  - move 25 Qc3 (best d6c5): loss 802 cp (-17 -> -819), win-prob 0.493 -> 0.0; FEN `1r3r1k/3n1p2/p1bp2p1/2N3RB/1qPpP3/3P2QP/6P1/R5K1 b - - 3 25`
  - move 24 Kh8 (best d7e5): loss 54 cp (0 -> -54), win-prob 0.5 -> 0.453; FEN `1r3rk1/3n1p2/p1bp2p1/6RB/NqPpP3/3P2QP/6P1/R5K1 b - - 1 24`
  - move 27 fxg6 (best f7g6): loss 30 cp (-860 -> -890), win-prob 0.0 -> 0.0; FEN `1r3r1k/3n1p2/p1bp2B1/2N3R1/2PpP3/3P2QP/6PK/q7 b - - 1 27`
- **stash-37:48.2** (result 1-0, Blackthink black):
  - move 42 Nxc5 (best d3c5): loss 1797 cp (-1294 -> -3091), win-prob 0.0 -> 0.0; FEN `8/kp6/p6p/P1PQ3P/2p2NK1/3n2p1/5q2/1RB5 b - - 6 42`
  - move 41 Qf2+ (best h2h1): loss 665 cp (-1600 -> -2265), win-prob 0.0 -> 0.0; FEN `8/kp6/p6p/P1PQ3P/2p2N2/3n1Kp1/7q/1RB5 b - - 4 41`
  - move 39 Qh4 (best d3e5): loss 378 cp (-883 -> -1261), win-prob 0.0 -> 0.0; FEN `8/kp2q3/p6p/P1PQ3P/2p2N2/3n2p1/6K1/R1B5 b - - 0 39`
  - move 28 dxc4 (best f6g4): loss 264 cp (0 -> -264), win-prob 0.5 -> 0.0; FEN `1k2r3/pp6/5n1p/P1bppq1P/2P2P2/2NP2p1/1BQ3K1/R3R3 b - - 1 28`
- **stash-37:7.2** (result 1-0, Blackthink black):
  - move 59 Qxd8 (best d2d8): loss 1897 cp (-1190 -> -3087), win-prob 0.0 -> 0.0; FEN `3N3k/2R5/5n1p/p4P2/7P/5Q1K/3q4/8 b - - 0 59`
  - move 42 Nf1 (best d2e4): loss 280 cp (-177 -> -457), win-prob 0.008 -> 0.0; FEN `6rk/6p1/p1R1N2p/3P4/5P1P/6PK/P2n2Q1/4q3 b - - 8 42`
  - move 54 h5 (best b2e5): loss 267 cp (-477 -> -744), win-prob 0.0 -> 0.0; FEN `6rk/2R3p1/3PNn1p/p4P2/6PP/5Q1K/Pq6/8 b - - 4 54`
  - move 53 Nf6 (best d7f6): loss 167 cp (-413 -> -580), win-prob 0.0 -> 0.0; FEN `6rk/2Rn2p1/3PN2p/p4P2/5QPP/7K/Pq6/8 b - - 2 53`
- **stash-37:4.2** (result 0-1, Blackthink black):
  - move 41 Rh3 (best b8f8): loss 276 cp (619 -> 343), win-prob 1.0 -> 1.0; FEN `1r5r/4q1k1/3p2p1/1p2n3/1P2PQ2/1BR2P2/8/3R2K1 b - - 0 41`
  - move 49 Kh6 (best h7h6): loss 166 cp (881 -> 715), win-prob 1.0 -> 1.0; FEN `1r6/2R4k/3p2p1/1p6/1P2P2q/1B3r2/1Q6/6K1 b - - 3 49`
  - move 40 Kg7 (best h6g7): loss 117 cp (525 -> 408), win-prob 1.0 -> 1.0; FEN `1r5r/4q3/3p2pk/1p2n3/1P2Pp2/1BR2P2/7Q/3R2K1 b - - 4 40`
  - move 21 a6 (best d4d3): loss 50 cp (92 -> 42), win-prob 0.707 -> 0.533; FEN `r1bq1r2/pp4k1/2np1bp1/6Np/P2pPp1P/1N3P2/1P2B1PK/2RQ1R2 b - - 2 21`
- **stash-33:27.2** (result 1-0, Blackthink black):
  - move 40 a6 (best g5g4): loss 468 cp (-1254 -> -1722), win-prob 0.0 -> 0.0; FEN `4r1k1/p4q2/1p2nP2/2p2Qp1/8/1P2NR2/P7/3R2K1 b - - 8 40`
  - move 41 Kf8 (best g8f8): loss 454 cp (-2639 -> -3093), win-prob 0.0 -> 0.0; FEN `4r1k1/5q2/pp2nP2/2p2Qp1/6N1/1P3R2/P7/3R2K1 b - - 1 41`
  - move 29 gxh5 (best e7d7): loss 339 cp (-3 -> -342), win-prob 0.499 -> 0.0; FEN `2r3k1/p3qp2/1p2n1p1/2p1P1pP/2N5/1P1rP3/P6Q/2R2RK1 b - - 0 29`
  - move 30 Rf8 (best d3d6): loss 225 cp (-359 -> -584), win-prob 0.0 -> 0.0; FEN `2r3k1/p3qp2/1p1Nn3/2p1P1pp/8/1P1rP3/P6Q/2R2RK1 b - - 1 30`
- **stash-33:9.1** (result 1-0, Blackthink white):
  - move 15 Bxf5 (best a1c1): loss 108 cp (160 -> 52), win-prob 0.962 -> 0.555; FEN `r2r2k1/1pqbbpp1/p1n1p2p/3pPn2/PP3B2/2PB1N2/2N2PPP/R2QR1K1 w - - 6 15`
  - move 7 O-O (best h2h4): loss 40 cp (96 -> 56), win-prob 0.729 -> 0.573; FEN `rnbqkb1r/pp3pp1/4p2p/2ppPn2/3P4/2PB1N2/PP3PPP/RNBQK2R w KQkq - 0 7`
  - move 2 c3 (best d2d4): loss 39 cp (39 -> 0), win-prob 0.539 -> 0.499; FEN `rnbqkbnr/pppp1ppp/4p3/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2`
  - move 19 Ncd4 (best f3d4): loss 29 cp (51 -> 22), win-prob 0.538 -> 0.508; FEN `1n1r2k1/1pqbbpp1/7p/1P1pPp2/5B2/2P2N2/2N2PPP/Q3R1K1 w - - 1 19`