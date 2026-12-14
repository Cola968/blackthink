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
