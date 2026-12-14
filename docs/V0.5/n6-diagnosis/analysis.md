### idx 138 (convert)  SF best b5d3 pv b5d3 h2h3 b6b5 d6e5 f7f6 e5h5  SF top3 [('b5d3', 522), ('f7f6', 481), ('a6c8', 409)]  stable=False
FEN `5r2/r4pk1/qp1Qp2p/1b1n4/p2P2NN/4P1P1/1P3P1P/R5K1 b - - 0 33`
- A: 25k b5d3 (loss 51), 12ms b5d3 (loss 51); regular 25k/100k/500k b5d3/f8g8/f8g8; SF-loss {'25000': 0, '100000': None, '500000': None}
- A0: 25k f7f5 (loss 477 GROSS), 12ms f7f5 (loss 477 GROSS); regular 25k/100k/500k f7f5/b5d3/b5d3; SF-loss {'25000': 522, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move b5d3 not gross (miss move f7f5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 391 within 50cp of forced miss 130 at 25k yet regular chose f7f5
    - hint: rule switch rescues: RFP_off@25000->b5d3, Futility_off@25000->b5d3, NMP_minoff@100000->b5d3, LMR_weak@100000->b5d3
- B0: 25k f7f5 (loss 477 GROSS), 12ms f7f5 (loss 477 GROSS); regular 25k/100k/500k f7f5/f8g8/b5d3; SF-loss {'25000': 522, '100000': None, '500000': 0}
    - hint: depth-resolved: 500k regular move b5d3 not gross (miss move f7f5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 296 within 50cp of forced miss 155 at 25k yet regular chose f7f5
    - hint: rule switch rescues: RFP_off@25000->b5d3, RFP_off@100000->b5d3, Futility_off@100000->b5d3, NMP_minoff@100000->b5d3, SEEPrune_off@25000->b5d3, SEEPrune_off@100000->b5d3, LMR_weak@100000->a6c8

### idx 149 (convert)  SF best e6h3 pv e6h3 c3d5 e7d6 d5f6 c2c8 f3f2  SF top3 [('e6h3', 584), ('a1e1', 557), ('e6c4', 230)]  stable=True
FEN `r2r3k/3PQ1pp/4B3/8/8/p1n2qP1/2R2P1P/R5K1 w - - 11 46`
- A: 25k a1e1 (loss 0), 12ms a1e1 (loss 0); regular 25k/100k/500k a1e1/e6c4/a1e1; SF-loss {'25000': 27, '100000': 354, '500000': 27}
- A0: 25k e6f7 (loss 606 GROSS), 12ms e6f7 (loss 606 GROSS); regular 25k/100k/500k e6f7/a1e1/a1e1; SF-loss {'25000': 570, '100000': 27, '500000': 27}
    - hint: depth-resolved: 500k regular move a1e1 not gross (miss move e6f7 only at lower budgets)
    - hint: rule switch rescues: SEEPrune_off@25000->a1e1, SEEPrune_off@100000->a1e1
- B0: 25k h2h3 (loss 614 GROSS), 12ms h2h3 (loss 614 GROSS); regular 25k/100k/500k h2h3/e6c4/e6c4; SF-loss {'25000': 584, '100000': 354, '500000': 354}
    - hint: A/B/E search-selection: forced ref 177 within 50cp of forced miss 77 at 25k yet regular chose h2h3
    - hint: rule switch rescues: SEEPrune_off@100000->a1e1

### idx 251 (quiet_defence)  SF best d8c8 pv d8c8 d1d3  SF top3 [('d8c8', -32), ('g8g7', -499), ('d8e8', -505)]  stable=True
FEN `r2r2k1/1p2pp1p/1p2b1p1/8/4P3/1NP2PP1/nKP3BP/3R3R b - - 1 18`
- A: 25k d8c8 (loss 0), 12ms d8c8 (loss 0); regular 25k/100k/500k d8c8/d8c8/d8c8; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- A0: 25k e6b3 (loss 475 GROSS), 12ms e6b3 (loss 475 GROSS); regular 25k/100k/500k e6b3/d8c8/d8c8; SF-loss {'25000': 508, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move d8c8 not gross (miss move e6b3 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -68 within 50cp of forced miss -377 at 25k yet regular chose e6b3
    - hint: rule switch rescues: RFP_off@100000->d8c8, Futility_off@100000->d8c8, NMP_minoff@100000->d8c8, SEEPrune_off@25000->d8c8, SEEPrune_off@100000->d8c8, LMR_weak@100000->d8c8
- B0: 25k e6b3 (loss 475 GROSS), 12ms e6b3 (loss 475 GROSS); regular 25k/100k/500k e6b3/d8c8/d8c8; SF-loss {'25000': 508, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move d8c8 not gross (miss move e6b3 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -51 within 50cp of forced miss -232 at 25k yet regular chose e6b3
    - hint: rule switch rescues: RFP_off@100000->d8c8, Futility_off@100000->d8c8, NMP_minoff@25000->d8c8, NMP_minoff@100000->d8c8, SEEPrune_off@25000->d8c8, SEEPrune_off@100000->d8c8, LMR_weak@100000->d8c8

### idx 396 (draw_defence)  SF best c7a6 pv c7a6 d4c6 a6c7 f4e3 f6e6 c6d4  SF top3 [('c7a6', -6), ('f6e7', -16), ('c7a8', -19)]  stable=True
FEN `8/2n2pp1/5k2/3p4/P2N1K2/2P2P2/8/8 b - - 6 48`
- A: 25k f6e7 (loss 11), 12ms f6e7 (loss 11); regular 25k/100k/500k f6e7/f6e7/c7a6; SF-loss {'25000': 10, '100000': 10, '500000': 0}
- A0: 25k c7e6 (loss 473 GROSS), 12ms c7e6 (loss 473 GROSS); regular 25k/100k/500k c7e6/c7a6/c7a6; SF-loss {'25000': 599, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move c7a6 not gross (miss move c7e6 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -119 within 50cp of forced miss -118 at 25k yet regular chose c7e6
    - hint: rule switch rescues: RFP_off@100000->c7a6, Futility_off@100000->c7a6
- B0: 25k c7e6 (loss 473 GROSS), 12ms c7e6 (loss 473 GROSS); regular 25k/100k/500k c7e6/c7a6/c7a6; SF-loss {'25000': 599, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move c7a6 not gross (miss move c7e6 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -78 within 50cp of forced miss -107 at 25k yet regular chose c7e6
    - hint: rule switch rescues: Futility_off@100000->c7a6

### idx 13 (draw_defence)  SF best b7g7 pv b7g7 h7h8 g7d7 d3d2 d7d5 e8e1  SF top3 [('b7g7', 0), ('f5g7', -569), ('b7d7', -626)]  stable=True
FEN `4r3/1R4bk/8/p2p1N2/P7/3p3P/1P4P1/6K1 w - - 0 46`
- A: 25k b7g7 (loss 0), 12ms b7g7 (loss 0); regular 25k/100k/500k b7g7/b7g7/b7g7; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- A0: 25k f5g7 (loss 563 GROSS), 12ms f5g7 (loss 563 GROSS); regular 25k/100k/500k f5g7/b7g7/b7g7; SF-loss {'25000': 569, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move b7g7 not gross (miss move f5g7 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 52 within 50cp of forced miss 41 at 25k yet regular chose f5g7
    - hint: rule switch rescues: RFP_off@25000->b7g7, RFP_off@100000->b7g7, Futility_off@100000->b7g7, NMP_minoff@100000->b7g7, SEEPrune_off@100000->b7g7, LMR_weak@25000->b7g7, LMR_weak@100000->b7g7
- B0: 25k b7g7 (loss 0), 12ms b7g7 (loss 0); regular 25k/100k/500k b7g7/b7g7/b7g7; SF-loss {'25000': 0, '100000': 0, '500000': 0}

### idx 464 (quiet_defence)  SF best c4b5 pv c4b5 f7a2 b5a5 g5g4 d3e4 h5h4  SF top3 [('c4b5', -1), ('c4c5', -167), ('c4d4', -336)]  stable=True
FEN `8/5b2/8/p3P1kp/1pK2p2/3B4/P4PP1/8 w - - 2 51`
- A: 25k c4b5 (loss 0), 12ms c4b5 (loss 0); regular 25k/100k/500k c4b5/c4b5/c4b5; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- A0: 25k c4b5 (loss 0), 12ms c4b5 (loss 0); regular 25k/100k/500k c4b5/c4b5/c4b5; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- B0: 25k c4c5 (loss 181 GROSS), 12ms c4c5 (loss 181 GROSS); regular 25k/100k/500k c4c5/c4b5/c4b5; SF-loss {'25000': 166, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move c4b5 not gross (miss move c4c5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -24 within 50cp of forced miss -67 at 25k yet regular chose c4c5
    - hint: rule switch rescues: RFP_off@25000->c4b5, RFP_off@100000->c4b5, Futility_off@25000->c4b5, Futility_off@100000->c4b5, NMP_minoff@25000->c4b5, NMP_minoff@100000->c4b5, SEEPrune_off@25000->c4b5, SEEPrune_off@100000->c4b5, LMR_weak@25000->c4b5, LMR_weak@100000->c4b5

### idx 49 (king)  SF best h7h5 pv h7h5 f3h2 g4h2 g2h2 c8a6 f1h3  SF top3 [('h7h5', -72), ('f7f5', -154), ('d8e8', -182)]  stable=True
FEN `rnbq1rk1/5pbp/1pp1p1p1/p2pP3/P2P1PnP/1NP2NP1/1P4K1/R1BQ1B1R b - - 2 13`
- A: 25k f7f6 (loss 192 GROSS), 12ms f7f6 (loss 192 GROSS); regular 25k/100k/500k f7f6/f7f6/h7h5; SF-loss {'25000': 199, '100000': 199, '500000': 0}
    - hint: depth-resolved: 500k regular move h7h5 not gross (miss move f7f6 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -48 within 50cp of forced miss -54 at 25k yet regular chose f7f6
- A0: 25k f7f6 (loss 192 GROSS), 12ms f7f6 (loss 192 GROSS); regular 25k/100k/500k f7f6/d8e7/h7h5; SF-loss {'25000': 199, '100000': None, '500000': 0}
    - hint: depth-resolved: 500k regular move h7h5 not gross (miss move f7f6 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -73 within 50cp of forced miss -92 at 25k yet regular chose f7f6
    - hint: rule switch rescues: LMR_weak@100000->h7h5
- B0: 25k b8d7 (loss 192 GROSS), 12ms b8d7 (loss 192 GROSS); regular 25k/100k/500k b8d7/h7h5/h7h5; SF-loss {'25000': 168, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move h7h5 not gross (miss move b8d7 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -79 within 50cp of forced miss -85 at 25k yet regular chose b8d7
    - hint: rule switch rescues: RFP_off@100000->h7h5, Futility_off@100000->h7h5, SEEPrune_off@100000->h7h5

### idx 66 (strategy)  SF best b5a4 pv b5a4 d3c2 h6h5 d2d3 g7g6 f3f4  SF top3 [('b5a4', -54), ('f8e8', -89), ('d6c6', -94)]  stable=True
FEN `1r3rk1/n1p2pp1/p2q1b1p/1p1p4/PP1P3P/2PBBP2/3Q1P2/R4K1R b - - 0 18`
- A: 25k b5a4 (loss 5), 12ms b5a4 (loss 5); regular 25k/100k/500k b5a4/b5a4/b5a4; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- A0: 25k a7c6 (loss 242 GROSS), 12ms a7c6 (loss 242 GROSS); regular 25k/100k/500k a7c6/b5a4/b5a4; SF-loss {'25000': 267, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move b5a4 not gross (miss move a7c6 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -75 within 50cp of forced miss -113 at 25k yet regular chose a7c6
    - hint: rule switch rescues: RFP_off@25000->b5a4, RFP_off@100000->b5a4, Futility_off@25000->b5a4, Futility_off@100000->b5a4, NMP_minoff@25000->b5a4, NMP_minoff@100000->b5a4, SEEPrune_off@25000->b5a4, SEEPrune_off@100000->b5a4, LMR_weak@25000->b5a4, LMR_weak@100000->b5a4
- B0: 25k b5a4 (loss 5), 12ms b5a4 (loss 5); regular 25k/100k/500k b5a4/b5a4/b5a4; SF-loss {'25000': 0, '100000': 0, '500000': 0}

### idx 148 (king)  SF best g3e4 pv g3e4 d6d5 e4d2 h4g6 d2b3 e8g8  SF top3 [('g3e4', -5), ('d1e3', -40), ('g3h1', -128)]  stable=True
FEN `3rk2r/1q1nb1p1/p2pp3/6Pp/1P3P1n/2Pp2NP/1P3Q2/R1BN1RK1 w k - 2 21`
- A: 25k d1e3 (loss 64), 12ms d1e3 (loss 64); regular 25k/100k/500k d1e3/d1e3/d1e3; SF-loss {'25000': 35, '100000': 35, '500000': 35}
- A0: 25k c1e3 (loss 340 GROSS), 12ms c1e3 (loss 340 GROSS); regular 25k/100k/500k c1e3/c1e3/d1e3; SF-loss {'25000': 354, '100000': 354, '500000': 35}
    - hint: depth-resolved: 500k regular move d1e3 not gross (miss move c1e3 only at lower budgets)
    - hint: rule switch rescues: LMR_weak@100000->g3h1
- B0: 25k c1e3 (loss 340 GROSS), 12ms c1e3 (loss 340 GROSS); regular 25k/100k/500k c1e3/c1e3/g3h1; SF-loss {'25000': 354, '100000': 354, '500000': 123}
    - hint: depth-resolved: 500k regular move g3h1 not gross (miss move c1e3 only at lower budgets)
    - hint: rule switch rescues: RFP_off@100000->g3h1, NMP_minoff@100000->d1e3, LMR_weak@100000->g3h1

### idx 169 (convert)  SF best g2g3 pv g2g3 c7c3 f3d4 d7b6 a8b8 b6d7  SF top3 [('g2g3', 378), ('f3d4', 327), ('g2h2', 319)]  stable=True
FEN `R1b5/2rn1pk1/p2r2p1/3p4/5NP1/P3PN1P/5PK1/1R6 w - - 8 36`
- A: 25k b1d1 (loss 243 GROSS), 12ms b1d1 (loss 243 GROSS); regular 25k/100k/500k b1d1/b1b4/b1b4; SF-loss {'25000': 317, '100000': None, '500000': None}
    - hint: depth-resolved: 500k regular move b1b4 not gross (miss move b1d1 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 142 within 50cp of forced miss 139 at 25k yet regular chose b1d1
- A0: 25k b1d1 (loss 243 GROSS), 12ms b1d1 (loss 243 GROSS); regular 25k/100k/500k b1d1/g4g5/b1b4; SF-loss {'25000': 317, '100000': None, '500000': None}
    - hint: depth-resolved: 500k regular move b1b4 not gross (miss move b1d1 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 228 within 50cp of forced miss 263 at 25k yet regular chose b1d1
- B0: 25k b1d1 (loss 243 GROSS), 12ms b1d1 (loss 243 GROSS); regular 25k/100k/500k b1d1/g4g5/b1b4; SF-loss {'25000': 317, '100000': None, '500000': None}
    - hint: depth-resolved: 500k regular move b1b4 not gross (miss move b1d1 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 196 within 50cp of forced miss 167 at 25k yet regular chose b1d1

### idx 180 (king)  SF best c6d4 pv c6d4 a4d4 e5d4 d1d4 c3d4 e3d4  SF top3 [('c6d4', -66), ('d5d4', -265), ('a6a5', -443)]  stable=True
FEN `r1b2rk1/5p1p/pPn3pP/3pp3/R7/BPq1P3/4KPP1/R2Q1B2 b - - 1 23`
- A: 25k c6d4 (loss 25), 12ms c6d4 (loss 25); regular 25k/100k/500k c6d4/c6d4/c6d4; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- A0: 25k d5d4 (loss 211 GROSS), 12ms d5d4 (loss 211 GROSS); regular 25k/100k/500k d5d4/c6d4/c6d4; SF-loss {'25000': 199, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move c6d4 not gross (miss move d5d4 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -153 within 50cp of forced miss -109 at 25k yet regular chose d5d4
    - hint: rule switch rescues: RFP_off@25000->c6d4, NMP_minoff@25000->c6d4
- B0: 25k c6d4 (loss 25), 12ms d5d4 (loss 211 GROSS); regular 25k/100k/500k c6d4/d5d4/c6d4; SF-loss {'25000': 0, '100000': 199, '500000': 0}
    - hint: depth-resolved: 500k regular move c6d4 not gross (miss move d5d4 only at lower budgets)
    - hint: E/time: 12ms moves ['d5d4', 'c6d4', 'c6d4'] nodes [13062, 22111, 22111] vs 25k move c6d4

### idx 196 (convert)  SF best d3c3 pv d3c3 f5f4 f3e5 c6c5 h3h4 g8g7  SF top3 [('d3c3', 370), ('g2g3', 340), ('f3d2', 299)]  stable=True
FEN `2b3k1/2r4p/p1p1p1p1/r4p2/P1P5/R2K1N1P/2P2PP1/4R3 w - - 0 31`
- A: 25k e1b1 (loss 277 GROSS), 12ms e1b1 (loss 277 GROSS); regular 25k/100k/500k e1b1/f3e5/f3d2; SF-loss {'25000': 299, '100000': None, '500000': 71}
    - hint: depth-resolved: 500k regular move f3d2 not gross (miss move e1b1 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 0 within 50cp of forced miss 35 at 25k yet regular chose e1b1
- A0: 25k e1e5 (loss 158 GROSS), 12ms e1e5 (loss 158 GROSS); regular 25k/100k/500k e1e5/e1e5/e1e5; SF-loss {'25000': 155, '100000': 155, '500000': 155}
    - hint: no mechanical hint
- B0: 25k e1e5 (loss 158 GROSS), 12ms e1e5 (loss 158 GROSS); regular 25k/100k/500k e1e5/e1e5/d3c3; SF-loss {'25000': 155, '100000': 155, '500000': 0}
    - hint: depth-resolved: 500k regular move d3c3 not gross (miss move e1e5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 50 within 50cp of forced miss 55 at 25k yet regular chose e1e5
    - hint: rule switch rescues: SEEPrune_off@100000->f3d2

### idx 209 (king)  SF best g5d2 pv g5d2 b6d4  SF top3 [('g5d2', -114), ('g5f4', -217), ('g5h6', -275)]  stable=True
FEN `8/5k2/1b6/p5B1/1pP1p3/1P5R/6r1/4K3 w - - 0 51`
- A: 25k g5e3 (loss 368 GROSS), 12ms g5e3 (loss 368 GROSS); regular 25k/100k/500k g5e3/g5e3/g5e3; SF-loss {'25000': 395, '100000': 395, '500000': 395}
    - hint: A/B/E search-selection: forced ref -213 within 50cp of forced miss -180 at 25k yet regular chose g5e3
- A0: 25k g5e3 (loss 368 GROSS), 12ms g5e3 (loss 368 GROSS); regular 25k/100k/500k g5e3/g5e3/g5h6; SF-loss {'25000': 395, '100000': 395, '500000': 161}
    - hint: no mechanical hint
- B0: 25k g5f4 (loss 123), 12ms g5f4 (loss 123); regular 25k/100k/500k g5f4/g5d2/g5d2; SF-loss {'25000': 103, '100000': 0, '500000': 0}

### idx 211 (convert)  SF best d4d3 pv d4d3 f6e6 a5a6 c8a8 d3e4 a8a6  SF top3 [('d4d3', 545), ('h5c5', 422), ('c3e1', 348)]  stable=False
FEN `2r5/8/5k2/P6R/P2K1bp1/2B5/7P/8 w - - 13 61`
- A: 25k h5c5 (loss 120), 12ms h5c5 (loss 120); regular 25k/100k/500k h5c5/h5c5/d4d3; SF-loss {'25000': 123, '100000': 123, '500000': 0}
- A0: 25k a5a6 (loss 396 GROSS), 12ms a5a6 (loss 396 GROSS); regular 25k/100k/500k a5a6/h5c5/h5c5; SF-loss {'25000': 541, '100000': 123, '500000': 123}
    - hint: depth-resolved: 500k regular move h5c5 not gross (miss move a5a6 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 354 within 50cp of forced miss 322 at 25k yet regular chose a5a6
    - hint: rule switch rescues: RFP_off@25000->h5c5, RFP_off@100000->h5c5, Futility_off@100000->h5c5, NMP_minoff@100000->h5c5, SEEPrune_off@100000->h5c5, LMR_weak@100000->h5c5
- B0: 25k a5a6 (loss 396 GROSS), 12ms a5a6 (loss 396 GROSS); regular 25k/100k/500k a5a6/h5c5/h5c5; SF-loss {'25000': 541, '100000': 123, '500000': 123}
    - hint: depth-resolved: 500k regular move h5c5 not gross (miss move a5a6 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 279 within 50cp of forced miss 231 at 25k yet regular chose a5a6
    - hint: rule switch rescues: RFP_off@100000->h5c5, Futility_off@100000->h5c5, NMP_minoff@100000->h5c5, SEEPrune_off@100000->h5c5, LMR_weak@100000->h5c5

### idx 212 (strategy)  SF best h6h5 pv h6h5 d5e3 g5g4 h3g4 e6g4 e3g4  SF top3 [('h6h5', -106), ('d8a5', -136), ('g8g6', -140)]  stable=False
FEN `1r1qkbr1/1p1n1p2/p1npb2p/3Np1p1/2P1P3/B2P1NPP/5PB1/1R1QR1K1 b - - 0 18`
- A: 25k b7b5 (loss 158 GROSS), 12ms b7b5 (loss 158 GROSS); regular 25k/100k/500k b7b5/h6h5/g5g4; SF-loss {'25000': 143, '100000': 0, '500000': None}
    - hint: depth-resolved: 500k regular move g5g4 not gross (miss move b7b5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 28 within 50cp of forced miss -6 at 25k yet regular chose b7b5
- A0: 25k b7b5 (loss 158 GROSS), 12ms b7b5 (loss 158 GROSS); regular 25k/100k/500k b7b5/b7b5/f7f6; SF-loss {'25000': 143, '100000': 143, '500000': 85}
    - hint: depth-resolved: 500k regular move f7f6 not gross (miss move b7b5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -106 within 50cp of forced miss -76 at 25k yet regular chose b7b5
    - hint: rule switch rescues: RFP_off@25000->b7b5, RFP_off@100000->f7f6, Futility_off@25000->b7b5, Futility_off@100000->b7b5, NMP_minoff@25000->b7b5, SEEPrune_off@25000->b7b5, SEEPrune_off@100000->b7b5, LMR_weak@100000->f7f6
- B0: 25k f7f6 (loss 79), 12ms f7f6 (loss 79); regular 25k/100k/500k f7f6/f7f6/f7f6; SF-loss {'25000': 85, '100000': 85, '500000': 85}

### idx 295 (convert)  SF best e3e1 pv e3e1 f2f1 e1f1 g2f1 c5c6 b1b3  SF top3 [('e3e1', 681), ('e5c6', 568), ('e5d7', 559)]  stable=False
FEN `2k5/6b1/pp2p2p/2q1npp1/2P5/P2rrPPP/3N1RQ1/1RB4K b - - 5 28`
- A: 25k c5c6 (loss 216 GROSS), 12ms c5c6 (loss 216 GROSS); regular 25k/100k/500k c5c6/c5c6/e3e1; SF-loss {'25000': 106, '100000': 106, '500000': 0}
    - hint: depth-resolved: 500k regular move e3e1 not gross (miss move c5c6 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 325 within 50cp of forced miss 340 at 25k yet regular chose c5c6
- A0: 25k g5g4 (loss 217 GROSS), 12ms g5g4 (loss 217 GROSS); regular 25k/100k/500k g5g4/h6h5/e3e1; SF-loss {'25000': 61, '100000': None, '500000': 0}
    - hint: depth-resolved: 500k regular move e3e1 not gross (miss move g5g4 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 451 within 50cp of forced miss 377 at 25k yet regular chose g5g4
    - hint: rule switch rescues: RFP_off@25000->e3e1, RFP_off@100000->g5g4, Futility_off@25000->e3e1, Futility_off@100000->g5g4, NMP_minoff@25000->g5g4, NMP_minoff@100000->e5c6, SEEPrune_off@25000->e3e1, SEEPrune_off@100000->g5g4, LMR_weak@25000->e3e1
- B0: 25k g5g4 (loss 217 GROSS), 12ms g5g4 (loss 217 GROSS); regular 25k/100k/500k g5g4/c8d7/g7f8; SF-loss {'25000': 61, '100000': None, '500000': None}
    - hint: depth-resolved: 500k regular move g7f8 not gross (miss move g5g4 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 347 within 50cp of forced miss 285 at 25k yet regular chose g5g4
    - hint: rule switch rescues: RFP_off@25000->e3e1, RFP_off@100000->g5g4, Futility_off@25000->e3e1, Futility_off@100000->g5g4, NMP_minoff@25000->g5g4, SEEPrune_off@25000->e3e1, SEEPrune_off@100000->g5g4, LMR_weak@25000->e3e1, LMR_weak@100000->g5g4

### idx 302 (convert)  SF best h5h4 pv h5h4 g3g4 f5g4 b4b5 a6a5 d1d4  SF top3 [('h5h4', 293), ('e8e5', 157), ('g7g5', 110)]  stable=True
FEN `1k1rr3/1pp3p1/p4n2/2PP1b1p/1PB1p3/P1N2pP1/5P1P/3RR1K1 b - - 1 23`
- A: 25k h5h4 (loss 0), 12ms h5h4 (loss 0); regular 25k/100k/500k h5h4/h5h4/h5h4; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- A0: 25k g7g5 (loss 230 GROSS), 12ms h5h4 (loss 0); regular 25k/100k/500k g7g5/h5h4/h5h4; SF-loss {'25000': 183, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move h5h4 not gross (miss move g7g5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 96 within 50cp of forced miss 28 at 25k yet regular chose g7g5
    - hint: rule switch rescues: RFP_off@25000->h5h4, RFP_off@100000->h5h4, Futility_off@100000->h5h4, NMP_minoff@100000->h5h4, SEEPrune_off@100000->h5h4, LMR_weak@25000->h5h4
- B0: 25k g7g5 (loss 230 GROSS), 12ms f6g4 (loss 285 GROSS); regular 25k/100k/500k g7g5/h5h4/h5h4; SF-loss {'25000': 183, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move h5h4 not gross (miss move f6g4 only at lower budgets)
    - hint: depth-resolved: 500k regular move h5h4 not gross (miss move g7g5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 62 within 50cp of forced miss 38 at 25k yet regular chose g7g5
    - hint: rule switch rescues: RFP_off@25000->h5h4, RFP_off@100000->h5h4, Futility_off@100000->h5h4, SEEPrune_off@100000->h5h4, LMR_weak@25000->h5h4

### idx 312 (quiet_defence)  SF best h2h4 pv h2h4 a8b7 f3f4 c6a7 b5f1 f7f5  SF top3 [('h2h4', -64), ('f3f4', -64), ('f3f6', -110)]  stable=True
FEN `qr3rk1/4bppp/1pn1p3/1BnpP2Q/8/P4RP1/1B1N1P1P/3R2K1 w - - 15 26`
- A: 25k h5g4 (loss 81), 12ms h5g4 (loss 81); regular 25k/100k/500k h5g4/h5g4/h5g4; SF-loss {'25000': 131, '100000': 131, '500000': 131}
- A0: 25k d1e1 (loss 293 GROSS), 12ms d1e1 (loss 293 GROSS); regular 25k/100k/500k d1e1/f3f4/f3f4; SF-loss {'25000': 301, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move f3f4 not gross (miss move d1e1 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -194 within 50cp of forced miss -199 at 25k yet regular chose d1e1
    - hint: rule switch rescues: Futility_off@100000->f3f4
- B0: 25k d1c1 (loss 275 GROSS), 12ms d1c1 (loss 275 GROSS); regular 25k/100k/500k d1c1/b2a1/f3f4; SF-loss {'25000': 303, '100000': None, '500000': 0}
    - hint: depth-resolved: 500k regular move f3f4 not gross (miss move d1c1 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -142 within 50cp of forced miss -174 at 25k yet regular chose d1c1
    - hint: rule switch rescues: RFP_off@25000->f3f4, SEEPrune_off@100000->f3f4, LMR_weak@100000->f3f4

### idx 318 (quiet_defence)  SF best d4c4 pv d4c4 c5e7 f4e3 d7b6 c4c1 e7f6  SF top3 [('d4c4', -89), ('d3a6', -243), ('d4a4', -261)]  stable=True
FEN `r3k2r/pp1n1ppp/2p1p1b1/2b5/3RPB2/3B1N1P/PP3PP1/3R2K1 w kq - 7 16`
- A: 25k d4c4 (loss 0), 12ms d4c4 (loss 0); regular 25k/100k/500k d4c4/d4c4/d4c4; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- A0: 25k d4a4 (loss 179 GROSS), 12ms d4a4 (loss 179 GROSS); regular 25k/100k/500k d4a4/d4c4/d4c4; SF-loss {'25000': 172, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move d4c4 not gross (miss move d4a4 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -161 within 50cp of forced miss -206 at 25k yet regular chose d4a4
    - hint: rule switch rescues: RFP_off@100000->d4c4, NMP_minoff@100000->d4c4, LMR_weak@25000->d4c4, LMR_weak@100000->d4c4
- B0: 25k d4a4 (loss 179 GROSS), 12ms d4a4 (loss 179 GROSS); regular 25k/100k/500k d4a4/d4a4/d4c4; SF-loss {'25000': 172, '100000': 172, '500000': 0}
    - hint: depth-resolved: 500k regular move d4c4 not gross (miss move d4a4 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -128 within 50cp of forced miss -116 at 25k yet regular chose d4a4
    - hint: rule switch rescues: RFP_off@100000->d4c4, LMR_weak@100000->d4c4

### idx 336 (convert)  SF best f6f5 pv f6f5 e4d6  SF top3 [('f6f5', 152), ('c4b3', 53), ('f4d5', 50)]  stable=True
FEN `3r2k1/1p5p/2p2pp1/p3P3/Pbp1Nn2/1P3N1P/2P3PK/1R6 b - - 2 28`
- A: 25k f6e5 (loss 158 GROSS), 12ms f6e5 (loss 171 GROSS); regular 25k/100k/500k f6e5/f6e5/f6f5; SF-loss {'25000': 149, '100000': 149, '500000': 0}
    - hint: depth-resolved: 500k regular move f6f5 not gross (miss move f6e5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 115 within 50cp of forced miss 76 at 25k yet regular chose f6e5
- A0: 25k c4b3 (loss 111), 12ms c4b3 (loss 124); regular 25k/100k/500k c4b3/f6f5/f6f5; SF-loss {'25000': 99, '100000': 0, '500000': 0}
- B0: 25k c4c3 (loss 176 GROSS), 12ms f6f5 (loss 0); regular 25k/100k/500k c4c3/f6f5/f6f5; SF-loss {'25000': 166, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move f6f5 not gross (miss move c4c3 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 125 within 50cp of forced miss 42 at 25k yet regular chose c4c3
    - hint: rule switch rescues: RFP_off@25000->f6f5, RFP_off@100000->f6f5, Futility_off@100000->f6f5, NMP_minoff@100000->f6f5, SEEPrune_off@25000->f6e5, SEEPrune_off@100000->f6f5, LMR_weak@100000->f6f5

### idx 348 (draw_defence)  SF best d7e7 pv d7e7 c1a1  SF top3 [('d7e7', 33), ('h5g7', 12), ('d7e8', 29)]  stable=True
FEN `3r1bk1/p2q1r1p/1p2p1p1/1PppPp1n/P4P1P/1P2P1P1/1B4R1/2RQ1BK1 b - - 11 23`
- A: 25k d7b7 (loss 55), 12ms d7b7 (loss 55); regular 25k/100k/500k d7b7/f8e7/d7e8; SF-loss {'25000': 138, '100000': None, '500000': 4}
- A0: 25k d5d4 (loss 174 GROSS), 12ms d5d4 (loss 174 GROSS); regular 25k/100k/500k d5d4/d7e8/d7e7; SF-loss {'25000': 230, '100000': 4, '500000': 0}
    - hint: depth-resolved: 500k regular move d7e7 not gross (miss move d5d4 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -117 within 50cp of forced miss -123 at 25k yet regular chose d5d4
    - hint: rule switch rescues: RFP_off@100000->d7e8, NMP_minoff@100000->d7e8
- B0: 25k d5d4 (loss 174 GROSS), 12ms d5d4 (loss 174 GROSS); regular 25k/100k/500k d5d4/d7b7/d7e7; SF-loss {'25000': 230, '100000': 138, '500000': 0}
    - hint: depth-resolved: 500k regular move d7e7 not gross (miss move d5d4 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -58 within 50cp of forced miss -66 at 25k yet regular chose d5d4
    - hint: rule switch rescues: Futility_off@100000->d7b7

### idx 361 (tactics)  SF best c3d4 pv c3d4 g1h2  SF top3 [('c3d4', 149), ('c7e7', -489), ('e8f7', -561)]  stable=True
FEN `3kb2r/2q3NN/3p1ppQ/2pP3p/p1P2P2/P1b4P/6P1/2R3K1 b - - 1 43`
- A: 25k c3d4 (loss 9), 12ms c3d4 (loss 9); regular 25k/100k/500k c3d4/c3d4/c3d4; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- A0: 25k c7e7 (loss 558 GROSS), 12ms c7e7 (loss 558 GROSS); regular 25k/100k/500k c7e7/c3d4/c3d4; SF-loss {'25000': 638, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move c3d4 not gross (miss move c7e7 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -110 within 50cp of forced miss -101 at 25k yet regular chose c7e7
    - hint: rule switch rescues: SEEPrune_off@100000->c3d4, LMR_weak@100000->c3d4
- B0: 25k c3d4 (loss 9), 12ms c3d4 (loss 9); regular 25k/100k/500k c3d4/c7e7/c3d4; SF-loss {'25000': 0, '100000': 638, '500000': 0}

### idx 416 (draw_defence)  SF best e7d5 pv e7d5 c3d5 c6d5 c4d5 c1g1 g3f2  SF top3 [('e7d5', -53), ('c6d5', -62), ('f6e6', -131)]  stable=True
FEN `8/pp2n3/2b2k1p/3Nnp2/2P5/1PN1P1KP/P1B1R3/2r5 b - - 14 33`
- A: 25k c6d5 (loss 14), 12ms c6d5 (loss 14); regular 25k/100k/500k c6d5/c6d5/e7d5; SF-loss {'25000': 9, '100000': 9, '500000': 0}
- A0: 25k f6f7 (loss 163 GROSS), 12ms f6f7 (loss 163 GROSS); regular 25k/100k/500k f6f7/e7d5/e7d5; SF-loss {'25000': 198, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move e7d5 not gross (miss move f6f7 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -102 within 50cp of forced miss -195 at 25k yet regular chose f6f7
    - hint: rule switch rescues: RFP_off@25000->f6e6, RFP_off@100000->c6d5, Futility_off@25000->f6e6, Futility_off@100000->c6d5, NMP_minoff@100000->e7d5, SEEPrune_off@100000->e7d5, LMR_weak@25000->f6e6, LMR_weak@100000->c6d5
- B0: 25k e7d5 (loss 0), 12ms e7d5 (loss 0); regular 25k/100k/500k e7d5/e7d5/e7d5; SF-loss {'25000': 0, '100000': 0, '500000': 0}

### idx 420 (quiet_defence)  SF best e3e4 pv e3e4 c1b3 f3f2 b3c5 b1c2 c5e6  SF top3 [('e3e4', -8), ('b1c2', -83), ('h3h4', -124)]  stable=True
FEN `3r4/8/2k2p2/6p1/6P1/4PK1P/3p4/1BnR4 w - - 2 76`
- A: 25k b1c2 (loss 102), 12ms e3e4 (loss 0); regular 25k/100k/500k b1c2/e3e4/e3e4; SF-loss {'25000': 75, '100000': 0, '500000': 0}
- A0: 25k f3f2 (loss 335 GROSS), 12ms f3f2 (loss 337 GROSS); regular 25k/100k/500k f3f2/f3f2/e3e4; SF-loss {'25000': 424, '100000': 424, '500000': 0}
    - hint: depth-resolved: 500k regular move e3e4 not gross (miss move f3f2 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -118 within 50cp of forced miss -96 at 25k yet regular chose f3f2
    - hint: rule switch rescues: RFP_off@100000->e3e4, NMP_minoff@100000->e3e4, SEEPrune_off@100000->e3e4, LMR_weak@100000->e3e4
- B0: 25k b1f5 (loss 317 GROSS), 12ms f3f2 (loss 337 GROSS); regular 25k/100k/500k b1f5/e3e4/e3e4; SF-loss {'25000': 422, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move e3e4 not gross (miss move b1f5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -84 within 50cp of forced miss -274 at 25k yet regular chose b1f5
    - hint: depth-resolved: 500k regular move e3e4 not gross (miss move f3f2 only at lower budgets)
    - hint: rule switch rescues: RFP_off@100000->e3e4, Futility_off@100000->e3e4, NMP_minoff@100000->e3e4, LMR_weak@100000->e3e4

### idx 442 (quiet_defence)  SF best d5f6 pv d5f6 a4b3 f6e4 g5g4 e4f2 g4g3  SF top3 [('d5f6', -54), ('d5f4', -335), ('d5e7', -384)]  stable=True
FEN `8/7p/6pP/2pnk1K1/B7/P7/1P6/8 b - - 1 48`
- A: 25k d5f4 (loss 376 GROSS), 12ms d5f4 (loss 376 GROSS); regular 25k/100k/500k d5f4/c5c4/c5c4; SF-loss {'25000': 281, '100000': 500, '500000': 500}
    - hint: A/B/E search-selection: forced ref -267 within 50cp of forced miss -225 at 25k yet regular chose d5f4
- A0: 25k c5c4 (loss 420 GROSS), 12ms c5c4 (loss 420 GROSS); regular 25k/100k/500k c5c4/c5c4/d5f4; SF-loss {'25000': 500, '100000': 500, '500000': 281}
    - hint: no mechanical hint
- B0: 25k d5f4 (loss 376 GROSS), 12ms c5c4 (loss 420 GROSS); regular 25k/100k/500k d5f4/c5c4/d5f4; SF-loss {'25000': 281, '100000': 500, '500000': 281}
    - hint: no mechanical hint

### idx 466 (quiet_defence)  SF best e7d8 pv e7d8 e1b1 d8c8 d5a8 b6a8 e3d5  SF top3 [('e7d8', 0), ('f6c3', -192), ('f6e5', -202)]  stable=True
FEN `4b2r/2q1kp1N/1n1p1bpQ/2pB3p/p1P1P3/P3N2P/5PP1/4R1K1 b - - 11 38`
- A: 25k f6c3 (loss 184 GROSS), 12ms f6c3 (loss 184 GROSS); regular 25k/100k/500k f6c3/e7d8/e7d8; SF-loss {'25000': 192, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move e7d8 not gross (miss move f6c3 only at lower budgets)
    - hint: A/B/E search-selection: forced ref 0 within 50cp of forced miss 0 at 25k yet regular chose f6c3
- A0: 25k f6d4 (loss 296 GROSS), 12ms f6d4 (loss 296 GROSS); regular 25k/100k/500k f6d4/f6d4/e7d8; SF-loss {'25000': 248, '100000': 248, '500000': 0}
    - hint: depth-resolved: 500k regular move e7d8 not gross (miss move f6d4 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -129 within 50cp of forced miss -142 at 25k yet regular chose f6d4
- B0: 25k f6d4 (loss 296 GROSS), 12ms f6d4 (loss 296 GROSS); regular 25k/100k/500k f6d4/e7d8/e7d8; SF-loss {'25000': 248, '100000': 0, '500000': 0}
    - hint: depth-resolved: 500k regular move e7d8 not gross (miss move f6d4 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -110 within 50cp of forced miss -98 at 25k yet regular chose f6d4
    - hint: rule switch rescues: Futility_off@100000->e7d8

### idx 467 (quiet_defence)  SF best c6e5 pv c6e5 f4e5  SF top3 [('c6e5', -77), ('c6e7', -100), ('f7f5', -105)]  stable=True
FEN `3r1rk1/ppq2pb1/2n1p1p1/3pN3/P2P1PP1/2P2R2/1P6/R1B1Q1K1 b - - 0 18`
- A: 25k c6a5 (loss 246 GROSS), 12ms c6a5 (loss 246 GROSS); regular 25k/100k/500k c6a5/d8c8/c7b6; SF-loss {'25000': 337, '100000': 86, '500000': None}
    - hint: depth-resolved: 500k regular move c7b6 not gross (miss move c6a5 only at lower budgets)
    - hint: A/B/E search-selection: forced ref -94 within 50cp of forced miss -85 at 25k yet regular chose c6a5
- A0: 25k c6a5 (loss 246 GROSS), 12ms c6a5 (loss 246 GROSS); regular 25k/100k/500k c6a5/d8c8/d8c8; SF-loss {'25000': 337, '100000': 86, '500000': 86}
    - hint: depth-resolved: 500k regular move d8c8 not gross (miss move c6a5 only at lower budgets)
    - hint: rule switch rescues: RFP_off@100000->d8c8, Futility_off@100000->d8c8, NMP_minoff@100000->d8c8, SEEPrune_off@100000->d8c8
- B0: 25k d8c8 (loss 98), 12ms d8c8 (loss 98); regular 25k/100k/500k d8c8/d8c8/d8c8; SF-loss {'25000': 86, '100000': 86, '500000': 86}

### idx 496 (quiet_defence)  SF best g2f2 pv g2f2 g4g6 a7b5 e5e4 b5c3 e4d3  SF top3 [('g2f2', -1), ('g2f1', -358), ('g2f3', -410)]  stable=True
FEN `8/N7/6P1/4k3/6r1/8/6K1/8 w - - 1 66`
- A: 25k g2f2 (loss 0), 12ms g2f2 (loss 6); regular 25k/100k/500k g2f2/g2f2/g2f2; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- A0: 25k g2f2 (loss 0), 12ms g2f2 (loss 6); regular 25k/100k/500k g2f2/g2f2/g2f2; SF-loss {'25000': 0, '100000': 0, '500000': 0}
- B0: 25k g2f2 (loss 0), 12ms g2f3 (loss 420 GROSS); regular 25k/100k/500k g2f2/g2f3/g2f2; SF-loss {'25000': 0, '100000': 409, '500000': 0}
    - hint: depth-resolved: 500k regular move g2f2 not gross (miss move g2f3 only at lower budgets)
    - hint: E/time: 12ms moves ['g2f3', 'g2f2', 'g2f3'] nodes [25331, 10901, 25331] vs 25k move g2f2
