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

## Results (2026-12-09, N3 `ae2d213b…995e`, 3+0.03, `balanced_8ply.txt`, H0 0 / H1 +10, alpha = beta = 0.05, concurrency 3, 4 vCPU cloud VM)
| test | pairs | result | verdict |
|---|---|---|---|
| IIR | 400 | LLR +0.35 at 300 pairs, final INCONCLUSIVE (log `N3_IIR_3p0.03.txt`) | not adopted |
| LMP | 80 (running) | -23.9 [-64.0, +15.5], LLR -0.72 | open |
| movegen speed build vs previous build (`claude/movegen-speed`, identical tree) | 45 | +161.2 [+109.1, +221.2] | H1 (pre-test: the baseline binary carried a debug counter; discarded as evidence) |
| movegen speed build, clean baseline, `balanced_8ply_confirm.txt` | 59 | +136.1 [+89.4, +188.1], LLR +2.70 (decision +3.01 at pair 56) | H1 accepted |
The speed result is a time-control effect of a tree-identical change (bench 5 = 55,472 nodes, bench 8 = 483,675, bench 6 with N3 = 109,384 nodes, perft/search/uci tests pass): +68..+87 % NPS measured under background load.
10+0.1 is queued (`SPEED3`); a shorter-than-3+0.03 advantage is expected at longer control. Before adoption the NPS must also be measured on an idle machine.
Bench note: `bench` ignored UCI options until commit "bench honours UCI search options"; node-count differences with options on now show the option is active (depth 5: IIR 51,926, LMP 25,164, Futility 40,363, SEEPrune 43,029, Razor 43,432, LmrFrac 46,560, CaptHist 55,363, LmrCut 55,111; depth 8: Singular 548,565, ProbCut 481,959 vs 483,675; Hindsight never triggered with the classical evaluator).
Profile (callgrind, N3, bench 5): `generate_legal` (every pseudo-legal move is made and unmade to test legality, 64-square scan, full list in quiescence) = 86 % of inclusive instructions before the movegen change.

## Speed build `claude/movegen-speed` (staged move generation), SPRT results
Same N3 net, same search, tree-identical (bench 5 = 55,472, bench 8 = 483,675, bench 6 with N3 = 109,384); only faster. H0 0 / H1 +10, alpha = beta = 0.05.
| Test | Set / TC | Pairs | Elo [95 % CI] | Verdict |
|---|---|---|---|---|
| SPEED | balanced_8ply, 3+0.03 | 43 | +161.2 [+109.1,+221.2] | H1, **pre-test only**: baseline was an instrumented binary |
| SPEED2 | confirm set, 3+0.03, clean baseline | 59 | +136.1 [+89.4,+188.1] | H1 |
| SPEED3 | balanced_8ply, 10+0.1 | 100 | +88.7 [+52.0,+127.5] | H1 accepted (LLR +2.53 at last print; final verdict PASS) |
Caveats, stated plainly:
- A callgrind job was started by hand while SPEED3 was running (about the first 40 pairs, `nice 19`, 4 vCPUs). The lower CI bound (+52) is far above the H1 value, and SPEED/SPEED2 agree in sign, so the verdict does not depend on those pairs, but they were not undisturbed. The chain now runs callgrind only after the SPRT stages.
- NPS: indicative +68..+87 % under background load (classical 407k to 767k, N3 about 390k to 680k). An idle-machine NPS number is still to be measured after the SPRT chain is quiet.
- The Elo values are a time-to-strength effect of a faster build (same search), not a search improvement. They are differences between Blackthink builds only.
Recommendation (owner decides, `main` untouched): the speed build is an integration candidate.

## LMP (S3) verdict
`N3_LMP_3p0.03`: **H0 accepted** at 340 pairs, Elo -22.0 [-41.9,-2.3], LLR -2.66. The CI excludes 0: LMP in this form is measurably weaker.
It stays off and is not to be re-activated without a changed formulation and a new SPRT.

## Label noise (N3 net, 60 self-play games, deep reference of 3000 nodes)
Measured by `tools/label_noise.py` (win-probability MSE of the label against the deep reference; raw data `docs/test-logs/v0.5/label-noise-n3.json`).
| Arm | Labels | Search nodes spent | MSE (win prob) +- SE | mean abs cp error |
|---|---|---|---|---|
| fixed | 1979 | 4.26 M | 0.001805 +- 0.000248 | 101.6 |
| adaptive (x4, 120 cp) | 2167 | 6.19 M | 0.001231 +- 0.000110 | 92.4 |
| fixed, equal cost | 2239 | 6.96 M | 0.001402 +- 0.000144 | 89.5 |
Reading, without over-claiming:
- Adaptive vs plain fixed: lower MSE (about 2 sigma if the two were independent; they are paired, so the true test is tighter), but it costs +45 % nodes.
- Adaptive vs fixed with the same node budget (the fairer comparison): the difference (0.00017) is smaller than its standard error (about 0.00018). **No demonstrated advantage over simply searching every sampled ply deeper.** In mean absolute error the equal-cost fixed arm is even slightly better.
- Sample is small (about 2000 labels per arm) and the reference is only 3000 nodes. Conclusion: adaptive node counts stay an off-by-default option; they are not shown to be worth it. Whether lower label noise gives a stronger net is untested (needs GPU training, Codex).

## Threat-input update cost (60 games, 6589 positions, N3 self-play)
Active threat features per position: mean 23.7, p90 44, max 62. Changed threat features per move: all 5.2 (p90 10, max 21), quiet 5.3, capture 8.1, pawn 4.3, king 3.0.
This replaces the earlier 3-game estimate of about 7. Piece-square inputs change 2-3 rows per move, so threat inputs would roughly triple the accumulator rows touched per move (about 2x to 3x update work), with a large share needing both adds and subtracts. No net, no NPS and no Elo measurement exists; cost/benefit remains a hypothesis.

## S3 group progress (3+0.03, `balanced_8ply`, N3, H0 0 / H1 +10)
| Candidate | Pairs | Elo [95 % CI] | Verdict |
|---|---|---|---|
| IIR | 400 | +7.8 [-9.8,+25.5] | inconclusive, not adopted |
| LMP | 340 | -22.0 [-41.9,-2.3] | H0, rejected |
| Futility (margin default) | 140 | +75.6 [+44.7,+107.8] | **H1 at first stage only**; replication (confirm set) and 10+0.1 are queued by `tools/chain/confirm.sh`. Not adopted yet. |
| SEEPrune | 60 | +76.5 [+33.4,+122.0] | running |
Futility and SEEPrune are large effects against the V0.4 search; these are differences between Blackthink builds, not absolute Elo. The chain scripts used are archived in `tools/chain/` (they live in `/home/user` on the VM; paths inside are VM paths).

## Speed build: NPS on a quiet machine (7 alternating runs, `nps_idle.sh`, raw: `docs/test-logs/v0.5/NPS_idle_speed.txt`)
Machine: shared cloud VM (Intel Xeon 2.1 GHz, 4 vCPU); no SPRT or profiler was running (the chain stage runs before the SPRT groups). Single thread.
| Test | Build | NPS median | min..max | nodes (all runs) |
|---|---|---|---|---|
| bench 8, classical | previous (S5) | 291,195 | 221,869..319,046 | 483,675 |
| bench 8, classical | speed build | 434,959 | 422,792..599,349 | 483,675 |
| bench 6, N3 net | previous (S5) | 222,778 | 208,350..288,612 | 109,384 |
| bench 6, N3 net | speed build | 488,321 | 373,324..549,668 | 109,384 |
Ratio of medians: classical x1.49, N3 x2.19. Every run of the speed build is faster than every run of the old build (ranges do not overlap). The node counts are identical in all 28 runs (exact functional parity).
Caveats: the spread inside a build is large (shared VM, noisy neighbours), so the ratio is only indicative (+49 % and +119 % here versus +68..87 % measured earlier under load). The Elo result at equal time stays the decisive evidence (SPEED3: +88.7 [+52.0,+127.5]).
Status of the speed build: SPRT H1 at 3 + 0.03 (two opening sets) and 10 + 0.1, tree-identical, quiet-machine NPS measured: **acceptance criteria met**; integration into `main` is the owner's decision.
