# N6 external follow-up: checkpoint, not acceptance

No user PC CPU use, no release or main change. Continuing the actual 500-game runner; all 500 are not yet completed.

## Mate-check prefilter
8 alternating paired depth-9 benches, all identically 336,326 nodes and identical scores/PVs. CPU usage aggregate 32.52s RC vs 30.80s filtered; 5.3% lower CPU usage, median paired throughput ratio 1.062x. Host contention substantial (individual RC/filtered CPU ratios 0.458..1.645); speed gain not established, do not claim until isolated repeat Windows/PGO. The 504 fixed-node exact parity and 733,365-move check oracle are complete.

## Actual-game critical cases
12 previously observed practical misses, full original move history, clear TT, identical options, both frozen H512 variants; SF11 fresh 500k unrestricted best and forced candidate search. 48/48 completed. Gross loss >=200cp:
- 100k: base 7/12, filtered RC 8/12.
- 500k: base 8/12, filtered RC 6/12.
Selected biased cases, not a population test; 500k judge has uncertainty. Four large losses and a fifth on another conversion are common; larger budget not universal repair.
- short-023, ply 35: baseline Bxh6, filtered RC Nc6 (500k SF11 loss 294cp). Replacing RC SEE only with baseline SEE restores Bxh6, but is diagnostic only. Both engines have identical root SEE for Bxh6 (-130); the only root legal-move SEE value difference is Bg5: old -330, RC 0. The h6 pawn is absolutely pinned to its king by Qh3 and cannot recapture Bg5: RC is correct in this direct example. So do NOT revert the pin correctness fix. The changed downstream tree matters; no proven faulty SEE arithmetic in this case. Full forced-move traces pending.
- short-027, ply34: from 542cp loss baseline to 3cp in candidate.
- short-050, ply42: 213cp to 49cp.
- short-073, ply81: 346cp to 0.
- short-077 ply73 same 583cp loss in both; short-097 ply112 same 751cp loss. Existing search/eval blind spots not introduced by RC.
- short-019 turns earlier false mate into correct mating move in RC; cold deeper base also solves it.
Full paired raw data published separately.
COMPLETED 158 VALID 158 TERMINATION {'CHECKMATE': 135, 'THREEFOLD_REPETITION': 18, 'INSUFFICIENT_MATERIAL': 2, 'FIFTY_MOVES': 2, 'STALEMATE': 1}
base all 83 WDL 61 12 10 points 80.72
base Laser 1.3 17 WDL 10 4 3 points 70.59
base Stash 27.0 16 WDL 13 2 1 points 87.5
base Stockfish 11 10 WDL 3 2 5 points 40.0
base Weiss 1.0 19 WDL 17 2 0 points 94.74
base Weiss 1.3 21 WDL 18 2 1 points 90.48
opt all 75 WDL 49 11 15 points 72.67
opt Laser 1.3 11 WDL 7 1 3 points 68.18
opt Stash 27.0 20 WDL 15 4 1 points 85.0
opt Stockfish 11 13 WDL 4 3 6 points 42.31
opt Weiss 1.0 13 WDL 10 2 1 points 84.62
opt Weiss 1.3 18 WDL 13 1 4 points 75.0
COMPLETE PAIR BLOCKS 0
OWN FAULTS []
