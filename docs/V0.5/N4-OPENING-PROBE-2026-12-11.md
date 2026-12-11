# Opening quality screen, 2026-12-11

Offline own-engine experiment based on Windows report c7e6ac2. No live bot,
main, training pack, or concurrent Windows workload changed. This does not
use external engine labels, opening weights, recommendations, or training data.
The completed public game https://lichess.org/cQNax9CI supplies legal move history only.

## Why
The old loss audit selects abrupt >=150 cp changes in the engine's own
annotations. Slow drift, including a confidently wrong evaluation, can escape
that filter. The new probe includes every Blackthink move in the first 14 moves,
uses full game history and resets search state for each independent unrestricted
and played-move search. It requires the requested network SHA256 and verifies
pure NNUE. A restriction or invalid/illegal position fails closed. It reports
last completed iteration nodes, not total nodes. Mate and same-move scores are
not converted into centipawn regret. Different root restrictions allocate
nodes differently; scores are screening signals, not true move regret.

## Measured Linux result
Own frozen N4 H256 sha256 f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1;
local ec6316c-line candidate binary SHA256 9f26574f2846356244063017da7bce6202722a838ded8de712341438107f635f.
Not the Windows deployment binary or N4b-B1. Options default, one thread,
64 MB hash, Ponder false, tablebases off where supported. 14 positions x two
node caps (100k, 1M), each with independent unrestricted and restricted search.
Five positions repeated at 5M nodes. All 66 searches completed. 5 unit tests,
2 illegal-input checks on real UCI engine, and Python compilation passed.

| Black move | Played | 1M unrestricted / cp | 5M unrestricted / cp | 5M played / cp |
|---|---|---|---|---|
| 10 | d7f8 | d7f8 +86 | d8c7 +69 | +69 |
| 11 | b7b6 | b7b6 +77 | b7b6 +66 | +64 |
| 12 | a6a5 | h7h6 +78 | h7h6 +67 | +31 |
| 13 | c8b7 | d8c7 +36 | c8d7 +20 | 0 |
| 14 | g7f6 | g7f6 +55 | h7h6 +31 | +49 |

All cp values are Black-to-move (own POV). N4 repeatedly predicts advantage
for Black and reproduces many actual moves in the lost game. It prefers c5
at 1M on move 1. This is a concrete screen for assessment/calibration and
search quality; not proof that each move is bad, not proof that N4b is weaker,
not a reason to ban the Sicilian. At 5M, the restricted search can even
score higher than the unrestricted search (move 14), hence do not treat gaps
as ground truth or add their values across moves.

## Windows next run
Use exact shipped exe and expected own net hashes. Repeat unchanged cases for
N4 and N4b-B1; then run the separately qualified search options on identical
binary/net/budget (e.g. --option CorrHist 1 if supported). If the disagreement
persists at deeper limits, inspect NNUE scores, pawn structures, kings and
pruning traces. Prioritize a dedicated balanced-opening holdout of whole games;
no evaluation targets from Lichess engine analysis. Do not select or train on
these game histories and simultaneously claim them as an independent holdout.

```powershell
python tools/n4_opening_probe.py --engine <exact-exe> --net <own-net> --net-sha256 <expected-sha> --nodes 100000 1000000 5000000 --output opening-audit.json
python -m unittest discover -s tests -p test_n4_opening_probe.py
```

This probe is diagnosis, not a released strength patch. The paired SPRT and
strong CCRL calibration remain prerequisites for any new Elo claim.
