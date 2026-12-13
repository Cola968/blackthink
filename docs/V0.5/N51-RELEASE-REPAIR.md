# N5.1 release repair — 2026-12-13

This is an isolated branch from 4e362db. No changes to the running Windows
combo experiment, its state, or its binary. No new release or deployment.
The local source does not contain Codex's private root-Syzygy adapter:
port the small source diff to the actual winning combo after its current
SPRT ends; do not replace the combo with this branch's executable.

## Narrow repair: ThreatTTValidate

The failed-null-move path accepted non-UPPER hash entries without checking
whether their normalized score actually satisfied the current child's beta.
That can treat a retained old move as a proven threat. The option
ThreatTTValidate=1 requires lower/exact bound, sufficient depth, score
at/above child beta, ordinary SEE-winning capture, geometry and legal king
safety. A TT move still remains a *hint*, not direct proof of a searched
cutoff. No new king pressure pruning, no move bans or position recognition.
Default 0 retains the frozen combo's behavior. Do not mix in other candidates.

Locally built with GCC C++20, all 15 direct checks pass (stale window, empty
move, retained move, shallow entry, UPPER bound, blocked slider and pin).
Classical bench 8: 303458 nodes both before and after with option off.
With the archived N3 net, ThreatOrdering+ThreatLMR, 25k nodes, the earlier
400 mate/defence diagnostic positions gave 192/200 mate and 198/200 defence
on both arms, zero changed moves. This is not a productive NNUE result or
evidence of Elo gain; WDL15 and C_R2 are only on the Windows machine.
Test with the production network if the combo is accepted or near the
threshold. If there is no measurable improvement, leave option off.
To compile the targeted test manually on GCC/clang use the project library
or link position, movegen, eval, search, see, tt, uci, nnue, sha256,
evaluator source files; test file tests/test_n51_threat_tt.cpp.

## Missing independent holdout: concrete fixture

tests/data/n51_prospective_515.csv defines exactly 515 legal positions from
515 distinct archived games, one per game, selected using a fixed seed,
material phase and side balance, before examining any new candidate.
The entire game is excluded when a position matches the 504 development
suite. All 515 network identities are distinct and disjoint from the 504.
This is a new prospective fixture, not the original 515 exclusion keys or
a proof of complete independence. Older archives might overlap training.
The manifest records source hashes. Never use these positions for training
or tuning. Before scoring, audit against ALL ancestor training and validation
packs for both WDL15 and C_R2, not just d2clean. Audit fails closed for an
overlap or corrupt shard. If any overlap occurs, regenerate from independent
PGNs with all relevant regression FENs excluded, and audit again. Archive
source histories must also be kept disjoint from training at game level
where provenance exists. Results on this prospective fixture are only an
additional measure, not a replacement for the existing 504 gate.

Usage when CPU is free, Python with python-chess and numpy:
  python tools/n51_release_holdout.py audit --suite tests/data/n51_prospective_515.csv --pack PATH_TO_PACK1 PATH_TO_PACK2 PATH_TO_ALL_OTHER_ANCESTOR_PACKS --out holdout-audit.json

Then supply a JSON config with executable and net paths:
  {"reference":{"exe":"C:/path/stockfish.exe"},
   "baseline":{"exe":"C:/path/n5.exe","net":"C:/path/wdl-15.bnn","options":{}},
   "candidate":{"exe":"C:/path/n51.exe","net":"C:/path/C_R2.bnn","options":{"ThreatOrdering":1,"ThreatLMR":1,"TM07":1,"ThreatTTValidate":1}}}

  python tools/n51_release_holdout.py score --suite tests/data/n51_prospective_515.csv --audit holdout-audit.json --config config.json --out holdout-result.json

Both engines use 1 thread, 128 MB hash, Move Overhead=0, OwnBook=false.
The judge is a separate Stockfish binary, 100k then 500k nodes on disputed
positions; gross loss >=150 cp, reference >=-150 cp. This is a finite
reference assessment, not an exact oracle. Store all chosen moves and
scores. Hashes of the suite, binaries, networks and options are recorded.
The pack checker passed a synthetic non-overlap test and rejected an
injected overlapping record. No production score is asserted.

## Release decision

1. Finish the current combo SPRT; use real W/D/L, CI, LLR, no forfeits.
2. Report actual corrected 504 counts for both nets/budgets. No speculation.
3. If one candidate satisfies the fixed quality and non-inferiority gate,
   do not add another search experiment. Use the independent holdout for
   validation, run the existing required technical gates and sign off.
4. Only if the combo narrowly misses the gate test this single isolated
   correction, on the same production binary/net/flags except for the
   patch. A positive point estimate alone is not proof of non-inferiority.
   If a candidate does not improve the agreed gate, do not claim a fix.
5. The production N5.1 release decision stays with the already agreed
   release gates and explicit user approval. No tag or Lichess deployment.
