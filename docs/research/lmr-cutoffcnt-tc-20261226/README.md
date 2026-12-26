# LmrCutoffCnt: time-control confirmation against MAX-A2 (pre-registered before the first game, 2026-12-25)

- **Question:** does `LmrCutoffCnt=1` gain strength in the MAX-A2 configuration under a clock?
- **Source:** MAX-A2 commit 39f631be; candidate = the same tree plus `port-39f631be.patch` (only the `src` changes of 61a01e95;
  three merge conflicts resolved by hand, MAX-A2 code kept).
- **Build (both):** PGO+LTO, recipe of `tools/research_scaling/pgo.sh` (`pgo_train.py`, 40 openings of `balanced_8ply.txt`
  from line 200, depth 13, option off in both profile runs; both profile runs searched 14,411,019 nodes). g++ 13.3.0.
  SHA-256 base 8e6d06b273a4cb10..., candidate ec22752a685863cf...
- **Off parity (`parity.py`):** 200 positions with the full MAX-A2 options, `go depth 10` and `go nodes 100000`: all info
  lines and best moves identical between base and candidate, and between plain Release and PGO+LTO.
- **Match:** 10+0.1, concurrency 3, **1,200 pairs**, `run.sh`, both sides Gen13 (134fc41c), Hash 64, PawnHist=1 ContHist=1
  CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; candidate only LmrCutoffCnt=1.
- **Openings:** `openings.txt` (SHA-256 c96175c80fbf51f8...), 1,200 distinct random 8-ply lines, |Gen13 10k-node score| <= 80,
  checked against the bt-canon-1 holdout digests, no end position shared with the screen.
- **Criterion:** confirmed only if the paired (pentanomial) 95 % interval of the final 1,200 pairs lies above zero.
  No interim stop, time forfeits counted. No other load on the 4-core host during the match.
- **If it cannot finish:** only an interruption of the host can cause that; the run resumes from the state file, and an
  unfinished run is reported as unfinished.
- No default or champion change whatever the result.

## Result (match finished 2026-12-26 02:53 UTC)

**Not confirmed.** The candidate is not shown to be stronger under a clock in the MAX-A2 configuration.

| pairs | games | W/D/L (candidate) | pentanomial | Elo, paired 95 % interval | time forfeits cand./base |
|---:|---:|---|---|---|---|
| 1200 | 2400 | 419/1576/405 | 34, 241, 625, 277, 23 | +2.0 [-5.7, +9.8] | 0/0 |

- The interval includes zero. It also lies below the screen's point estimate (+22.3 at 30,000 fixed nodes, bare defaults).
  The two runs differ in configuration, build and limit, so this match does not say which of these explains the gap.
- `match.log` also prints an SPRT verdict (H0 accepted). It is informational only: the registered criterion is the
  interval above, and the run used `--no-sprt-stop`.
- All 1,200 pairs were played in one run (21,264 s). Besides the match, the host only ran the idle waiter and a few
  short status checks, state-file compressions and pushes.
- Evidence: `match.log` (work paths replaced by `<work>`), `state.jsonl.gz`, `games.pgn.gz`.
- `LmrCutoffCnt` stays off by default; no default or champion change.
