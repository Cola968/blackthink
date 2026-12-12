# N5 offline search trials on W39, 2026-12-12

The baseline is bb33250 with WDL15. SHA-256 identities are pinned in
`tools/n5_accept_w39.py`. Local copies in `build/n5/recovery/frozen-bb33250`
are separate from every test binary. Source experiments start at 07dd945,
with the same frozen switches. No net training, external calibration or
deployment is part of this test. All binaries are private local artifacts.

## Experiment

**Offline result: tactical gate failed.** Local package
`build/n5/recovery/N5-WDL15-TB-offline.zip`, executable SHA-256
`6f8896a2e91d2990db3543f39e27ec35cec9d72b52e5d6f0173c961bc75aabd9`.
This is the exact measured Syzygy arm on the 07dd945 search. The
development fixes for disabled histories and singular extensions are
separate. No relink after testing. Set EvalFile and SyzygyPath explicitly
as in OFFLINE.txt. The ZIP does not contain table files.

The independent confirmation scored 28/64/28 against bb33250, 0.0 Elo
[-36.9,+36.9], zero forfeits. Across ten 60-game screens and two 120-game
confirmations there were 840 games. Nine time forfeits occurred in the
screens. No rating claim or non-inferiority conclusion follows.

| Gross misses out of 504 | 25k | 12 ms |
|---|---:|---:|
| N4b + B1 |23 (4.56%)|20 (3.97%)|
| bb33250 + WDL15 |19 (3.77%)|16 (3.17%)|
| N5 WDL15 + root tables |19 (3.77%)|17 (3.37%)|

The 50% reduction target is missed. Perft, search, 42 wrong-clock TT
checks, futility checks, UCI stop, 10 immediate ponder hits, 632 SEE
captures and 1/2/4-thread legal PV smoke checks passed. The local
`syzygy-gates.log` records moves, PVs and scores. Quick database 9/10
development and 1/1 holdout. The wrapper exited 1 as required.

| Historical regression | 1.5M | 5M |
|---|---|---|
| TroutBot | f7f5, 0 cp, fail | a8d8, -15 cp, pass |
| Ray-bot | b6a5, +49 cp, fail | b6a5, +35 cp, fail |
| COS8ys26-43 | d2d4, -740 cp, fail | outside quick budget |
| SoloBot 34 | b4b3, -371 cp | b4b3, -371 cp |
| SoloBot 54 | d8e8, mate -2 | d8e8, mate -2 |
| McDonalds1955 72 | c8f8, -1417 cp | a4a1, mate -8 |

The last two are forced losses, not avoid-move passes. The earlier
analysis in 07dd945 remains applicable. At 1.5M both key replies
d4e5 and c3e4 were reached without reduction. Do not infer a missing
re-search from a reduced fail-low. Keep threat recognition, defence
around the king and conversion as priorities in the own-data training plan.

Ryzen 7 5700X, AC CPU limit unchanged, GPU unused. Windows llvm-mingw
20261202 clang++, C++20, O3, znver3, AVX2, static, LTO, PGO from the
depth-9 WDL15 bench, 32 MiB stack. Each build has its own source,
profile, executable and result paths. The original switches were already
implemented but compiled out. The script activates each independently and
applies required context fixes. It also tests all five together, the
three positive individual search/time screens together, ProbCut, a
separate native tablebase adapter, and a root verification experiment.
The latter rechecks reduced root alternatives within 25 cp of alpha when
the reduction is at least two plies. It never forces a move.

See [paired results](N5-recovery-pairs.csv) and [position results](N5-recovery-positions.csv).
Candidate first. Both sides use WDL15, one thread, 16 MiB hash, OwnBook
off, three pairs in flight, below normal priority. Pinned Blackthink runner,
actual threefold and 100 halfmoves, no early draw claims. Balanced 8-ply
confirmation book, paired colours. Fixed sample screens use lines 1–30
excluding comments, 0.6+0.006 and 10 ms overhead. Confirmation uses
31–90, 1.5+0.015 and 35 ms. The nominal paired 95% intervals are descriptive,
unadjusted for selection. Runs with time forfeits are contaminated. No
SPRT acceptance or CCRL conversion is implied.

## Independent positions

`tests/data/n5_recovery_504.csv` contains 84 examples in each of six
groups, 42 per side. These came from 177 games in the local Blackthink
calibration archive, at most four per game. Categories are automatic
proxies selected before the candidate runs with local Stockfish 19 at
24k nodes, two PVs. They do not prove an outcome or uniquely correct move.
No evaluation scores from another engine are used for training.
The 28 critical lines in `tests/data/n5-critical.txt` are parity fixtures only.
Historical Lichess cases are separate regressions.

Each engine starts every position with ucinewgame. Test 25k nodes and
12 ms separately with zero GUI reserve. The latter is a very short and
noisy time test. NodeTM only changes game-clock decisions. Record last
completed depth, median reported NPS and changes in the first move of the
last two iterations. The judge uses a fresh 100k-node search and a forced
100k-node search of each different move. A gap of at least 120 cp triggers
a 500k-node verification. Count a gross miss only when the deeper unrestricted
score is at least -150 cp and the confirmed loss is at least 150 cp.
Mate maps to 10000 cp by sign. Rates use all 504 as denominator. The 50 cp
counts are from the first pass. Scores are finite searches. A single
changed case moves the rate by 0.20 percentage points. Several positions
per game and selection on this suite limit inference.

Syzygy uses the project adapter at e97d21dba5e7b8a1f2369b736d9d7277821a7fd0
and [Fathom](https://github.com/jdart1/Fathom) c9c6fef0dddc05d2e242c183acf5833149ab676d
(MIT, separate local checkout, retain its license on redistribution).
The local 3–5 piece tables passed 109 WDL/DTZ/50-move oracle cases, with
30 root hits on 504 timed positions. Restricted and node searches skip
the root shortcut. The adapter remains experimental.

## What changed

The frozen binary had both experimental histories disabled. Enabling them
exposed two defects. A QSearch check evasion could use the previous
sibling's predecessor. A fail-low node could learn from a capture because
the TT move only recorded alpha raises. The source now records the actual
QSearch predecessor and classifies the best searched move separately
from the TT move. Synthetic TT scores distinguish a best capture from
a best quiet at the same fail-low node. The original code scored 0/0/1
on evasion context, capture exclusion and quiet learning. The patch
scored 1/1/1. Singular verification also skips forced moves and counts
only actual alternatives. None of these switches is enabled by default.
The quick wrapper now owns and closes its UCI session, using the same
shared database and historical-move criterion. The separate Python
runner hung after printing complete results on three timed reproductions.
The valid UCI load message is unchanged.

The strongest tactical screen was continuation history with 80/84
within 50 cp at both budgets versus 77/84 for bb33250. The 120-game
confirmation scored 31/63/26, +14.5 [-25.9,+55.3] without forfeits.
But the gross counts were 20/16 versus 19/16 and the previously avoided
Trout move returned at 5M. Both mandatory positions failed both budgets.
Reject. ProbCut avoided the Trout move twice but went 9/33/18. All
tested search variants repeated the Ray move. No new search default.
The two combinations went 23/17 and 21/20 gross. Their forfeits and
misses preclude promotion regardless of the paired point estimates.

## Exact endgame checks

`tools/n5_recovery_endgames.py` compares a single 50 ms choice against
local python-chess WDL probes with zero initial halfmove clock. Each
sample has 128 wins and 128 draws evenly divided by side. These are
synthetic 5-piece tests, independent of all engine choices. They check
preserving a result in one move, not converting a whole game.

| Test | N4b | bb33250 | Continuation | N5 with root tables |
|---|---:|---:|---:|---:|
| Random, seed 5700 |255/256|256/256|255/256|256/256|
| Unique saving move, seed 5701 |230/256|238/256|229/256|256/256|
| Wins kept in unique sample |104/128|113/128|104/128|128/128|
| Draws kept in unique sample |126/128|125/128|125/128|128/128|

Run again with `--unique` for the second sample. Require at least
five legal moves, a single WDL-preserving choice and DTZ of at least
five for wins. This deliberately difficult subset gives a specific
endgame improvement. It does not estimate an overall game error rate.
Both probes read the same underlying local tables.

## NNUE

Production WDL15, 178428 state comparisons including 43322 null moves,
28 critical lines and 256 random walks, no accumulator, perspective or
integer evaluation mismatches. Conservative bounds were 9230 for an
accumulator, 31875 for a 16-bit product, 260100000 for a vector lane
and 2523633459200 after widening and scaling. The original executable
also reported no accumulator mismatches on 13M nodes across Trout and Ray.

The read-only preparation checks the d2clean-v1 manifest and each of 64
files. Counts are 22500158 train and 2507889 validation. Keep A frozen.
B uses the existing A2-H256 checkpoint with two low-rate QAT epochs.
C proposes replacing 10% of training labels with N5 40k searches, keeping
WDL and validation unchanged. It requires separate permission. Pin the
old WDL recipe at c0adaff separately from the warm-start trainer 74d1d41.
Do not start a job from an old command line. D stays parked.

The limited pilot used 192 distinct games, 64 samples per phase, and
compared the same N5 teacher at 160k. One mate was excluded from cp
differences. This measures self-consistency, not absolute label quality.

| Nodes | Same move /192 | MAE cp | Median cp | Gap ≥150 /191 | Positions/s | Hours per million, 1T |
|---|---:|---:|---:|---:|---:|---:|
| 8000 |126|64.53|30|20|248.21|1.12|
| 16000 |139|54.82|24|16|154.16|1.80|
| 40000 |147|35.65|16|5|61.57|4.51|

## Reproduction on W39

Use the qa-venv Python and a fresh output directory with the pinned inputs
in the existing W39 layout. The binaries and logs stay under build/n5/recovery.
The judge and tablebase tool need local dependencies. Keep timed tests isolated.

1. Run `tools/n5_prepare_nnue.py --full` for preflight only.
2. Run `tools/n5_build_recovery.py` with the variant names in the CSV excluding N4b and N5.
3. Run `tools/n5_recovery_compare.py positions` with all names, then
   `tools/n5_recovery_judge.py judge singular+cont_hist+node_tm root_verify`.
4. Run `tools/n5_recovery_compare.py match` with the variants, then
   `tools/n5_recovery_compare.py confirm cont_hist` and `tools/n5_recovery_export.py`.
5. Run `tools/n5_recovery_gate.py cont_hist` and `tools/n5_test_context.py`.
   Gate failure must propagate. Keep the two mandatory positions, the shared
   database and known forced losses separate. Do not ban any move in the engine.
