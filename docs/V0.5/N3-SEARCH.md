# N3 search re-test and S3 techniques (branch `claude/search-n3-prune`; results land on `claude/n3-search-retest`)

Net: N3 `ae2d213b…995e` (Codex), engine = this branch with every new option off (bench 5 unchanged = 55,472 nodes, checked by the chain). Candidate and baseline are the same
binary and net; the candidate differs only by UCI options. SPRT H0 0 / H1 +10, alpha = beta = 0.05, 3+0.03, `balanced_8ply.txt`, concurrency 3, one timing-sensitive job at a time
(`tools/search_queue.py`, restart-safe). Logs: `docs/test-logs/v0.5/search-n3/` on `claude/n3-search-retest`. Nothing is adopted from a single SPRT: replication on
`balanced_8ply_confirm.txt` and 10+0.1 are required first (STRENGTH-PLAN rules).

## What the code review found (src/search.cpp, 525 lines)
Present: PVS, aspiration windows, TT, check extension, reverse futility, null move (with verification from depth 10), LMR (quiet moves only), killers, history (+ optional S2: gravity, continuation, LMR-history, correction history, adaptive LMR), SEE in qsearch.
**Missing** (potential, not measured): internal iterative reduction, late move pruning, futility pruning of quiets, SEE pruning in the main search, razoring, singular extensions, ProbCut, capture history, static-eval caching in the TT, any history-based pruning, any time-management logic beyond a fixed budget.

## S3 options implemented (all default 0)
| option | rule |
|---|---|
| `IIR` | depth >= 4 and no hash move -> depth - 1 |
| `LMP` | non-PV, not in check, depth <= 6, quiet non-killer move number >= (3 + depth^2) / (improving ? 1 : 2) -> skipped |
| `Futility` (`FutMargin` 110) | same conditions: static eval + margin * depth <= alpha -> quiet moves skipped |
| `SEEPrune` (`SEEQuiet` 60, `SEECapture` 100) | non-PV, depth <= 6: moves whose SEE is below -margin * depth are skipped |
| `Razor` (`RazorMargin` 250) | non-PV, depth <= 2, static eval + margin * depth <= alpha -> verified by quiescence, returned if still <= alpha |
Pruning never touches the first move, promotions, positions in check or scores near mate. Queue order: S3 (five singles + the cumulative bundle `S3all`), then S2, then the S parameters.

## Not done (no claim)
Singular extensions and ProbCut (need an excluded-move mechanism / a capture re-search; next), capture history, time management and tactical weakness analysis of N3: the 326 available N3-vs-N2 games
(Codex PGNs) contain no time forfeits and N3 lost 23/200 (5,000 nodes) and 11/126 (3+0.03) games; that is too little to say anything about tactics. A useful analysis needs N3's losses replayed at higher depth to find the
first move where the 5,000-node score and the deep score disagree by > 150 cp; planned as a script on top of `tools/pcr_vref.py`.
SPSA: `tools/spsa.py` (restart-safe, paired self-play, state file) with a synthetic-objective self-test (passes: error 25/48 option units after 800 noisy iterations on a toy objective). SPSA proposes values only; adoption needs the SPRT protocol.
