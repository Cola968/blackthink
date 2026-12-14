# N6 RFP reliability experiments
Base: RC 1b665bf05f8c52f27bd58d92c457ddda4d253460, unchanged H512 SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9. Linux, Threads=1, Hash=64, TM07=0, identical 25k node screen across all 504 development positions. Holdout unopened. No owner's Windows CPU use, no live changes.

## TT-conflict RFP gate
When a sufficiently deep upper/exact TT bound contradicts static evaluation, block only RFP. SHA256 baef59a586db7940d5b6ef0efb4bdc4afdbc176bd984c2db591b8a6f8f6f52b9. All 504 bestmoves unchanged; 5 scores and 12 reported completed-iteration node counts changed. Reject as a targeted resolution of the 25k move-quality gate; this result says nothing definitive about longer budgets or match Elo.

## Quiet-history RFP gate
Increase RFP margin by 50% only for a quiet TT move with negative butterfly history. SHA256 d4024b4feff17c6530a3c1e350f06c748345783c52363078b6d82a1a37061bc9. All 504 completed; 3 bestmove changes, 5 score changes, 51 reported completed-iteration node-count changes. Fresh Stockfish 11 500k separate searchmoves: index 8 ref/base/candidate -13/-13/-13; 206 +544/+544/+562; 347 -153/-152/-159. No gross rescue or regression among changed moves on this judge. Do not promote; no holdout/SPRT.

## 500-game audit checkpoint
All 29,696 moves screened at SF11 10k nodes, no errors. Non-forced base 14,446 / 416 gross / 133 practical; opt 14,976 / 419 gross / 142 practical. Gross means at least 200cp loss; practical additionally requires best > -300cp and played < +300cp. The 10k screen is preliminary. 1,820 suspects selected for 500k reference; recorded checkpoint 396 unique, zero errors; base 198 scored/44 gross/9 practical; opt 198/53/19. Selected subset, not a population-wide blunder-rate estimate. Exact theoretical WDL5 audit of 406 non-forced positions with both root and child locally covered by <=4-piece data: zero WDL5 decreases. No claim for uncovered material, actual repetition or halfmove-clock outcome.

Next isolated experiment: retain a completed, in-window, clearly better root candidate if the old PV was searched first at full depth and the rest of the iteration is interrupted. Candidate code archived as a patch; no promotion without actual comparison.
