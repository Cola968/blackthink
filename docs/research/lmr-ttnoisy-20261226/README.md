# LmrTTNoisy: screen and conditional confirmation against MAX-A2 (registered before the first game, 2026-12-26)

- **Idea:** if the node's hash move is a capture or promotion (and was searched), late quiet moves are reduced one ply
  more. New option `LmrTTNoisy`, default 0; own implementation of a publicly known idea. No trace of an earlier test in
  the repository's branches or in issue #57.
- **Source:** MAX-A2 39f631be + commit d41faafe. Base and candidate PGO+LTO, g++ 13.3.0, `pgo_train.py` (40 openings of
  `balanced_8ply.txt` from line 200, depth 13, option off; both profile runs 14,411,019 nodes).
  SHA-256 base 8e6d06b273a4cb10..., candidate 8f557fa9321fb3f1...
- **Off parity (`parity.py`):** 200 positions, full MAX-A2 options, depth 10 and 100,000 nodes: identical.
  With the option on: 13 and 19 best moves differ.
- **Tests:** `lmr_tt_noisy` passes; `futility_check` (does not compile) and `nnue` fail on base and candidate alike.
- **Screen:** 30,000 nodes per move, **1,500 pairs**, concurrency 4, Gen13 (134fc41c), Hash 64, both sides PawnHist=1
  ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1.
  Openings `openings-screen.txt` (SHA-256 34e4098966b3e009...).
- **Rule:** only if the paired 95 % interval of all 1,500 pairs lies above zero does the confirmation follow. Otherwise
  stop; no further variant on these openings.
- **Confirmation:** 10+0.1, concurrency 3, **1,200 pairs**, same options, openings `openings-tc.txt` (SHA-256 c30c6042d087bc45...), no
  interim stop, time forfeits counted; confirmed only if its paired 95 % interval lies above zero. It runs to the end even
  if that is after 08:30 UTC.
- **Openings:** 2,700 random 8-ply lines, |Gen13 10k-node score| <= 80, distinct end positions, none shared with the two
  LmrCutoffCnt sets, checked against the bt-canon-1 holdout digests (`make_openings.py`).
- No default or champion change whatever the result.

## Screen result (2026-12-26 03:37 UTC): passed

1,500 pairs, W/D/L 740/1607/653, pentanomial [64, 345, 604, 414, 73], Elo +10.1, paired 95 % interval [+1.9, +18.3],
forfeits 0/0 (`screen.log`, `screen.pgn.gz`). The lower bound is above zero, so the registered 10+0.1 confirmation
started. A fixed-node screen is not evidence of a gain under a clock.

## Confirmation result (2026-12-26 09:35 UTC): not confirmed

| pairs | games | W/D/L (candidate) | pentanomial | Elo, paired 95 % interval | time forfeits cand./base |
|---:|---:|---|---|---|---|
| 1200 | 2400 | 410/1615/375 | 25, 235, 648, 264, 28 | +5.1 [-2.5, +12.6] | 0/0 |

- The interval includes zero, so the registered criterion is not met. The point estimate is positive, which is not proof
  of a gain.
- `tc.log` also prints an SPRT verdict (H0 accepted); informational only, the run used `--no-sprt-stop`.
- All 1,200 pairs in one run (21,464 s). Besides the match, the host ran only the idle waiter, short status checks,
  state compressions and pushes. Evidence: `tc.log`, `tc-state.jsonl.gz`, `tc.pgn.gz`.
- `LmrTTNoisy` stays off by default.
