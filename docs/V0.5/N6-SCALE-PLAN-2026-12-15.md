# N6 scalable training plan (1M / 5M / 25M independent human positions) - PLAN ONLY

Status: plan. Nothing is started. Labeling, training and GPU/CPU use need explicit owner approval and coordination with Codex.
Rules unchanged: Blackthink is its own teacher (N5.1 exe + C_R2, same recipe); Stockfish only as external judge; no foreign nets/labels; no 504/515/sealed/budget-study positions in training; acceptance criteria unchanged; no release, no Lichess change.

## 1. Measured hardware throughput (8 workers, exclusive CPU, Ryzen 7 5700X)

Source: logs labA/labB of the paired labeling (2026-12-15) and the earlier 40k labeling.

| Job | Measured | Rate |
|---|---|---|
| Paired 40k + 400k, 58,842 rows | 19:10:48-19:39:32 = 1,724 s | 34.1 rows/s |
| Paired 40k + 400k, first 10,000 rows | 301 s | 33 rows/s |
| 40k only, 99.7k rows (earlier run) | ~15 min | ~111 rows/s |
| derived: 400k only (paired minus 40k part) | | ~49 rows/s |

Derived values are subtractions of measured values, not separate measurements. A fixed per-position cost (fresh game, process, net load) is large: 400k nodes are 10x the nodes of 40k but cost only ~2.3x the time.

Note on the shared table (36 h per 1M at 400k): it assumes ~7.7 rows/s. Our measurement is 34 rows/s paired (~49 rows/s for 400k alone), i.e. 1M rows take ~8 h paired, not 36 h. The difference must be checked with Codex (assumed worker count or shared CPU?). If Codex runs SPRTs at the same time, the rate drops.

## 2. Runtimes from measured rates (8 workers, exclusive)

Progressive scheme: label everything at 40k, relabel at 400k only the uncertain share f. f = 0.35 is an ASSUMPTION (tactical share was 26 % in our packs plus unstable positions); it must be measured on the first 100k rows before scaling.

| Positions | 40k only | progressive (f=0.35) | 400k + 40k for all |
|---|---|---|---|
| 1M | 2.5 h | 4.5 h | 8.2 h |
| 5M | 12.5 h | 22.4 h | 40.7 h |
| 25M | 62.6 h (2.6 d) | 112 h (4.7 d) | 204 h (8.5 d) |

Excluding rejected rows (~7 % at both budgets), PGN reading and overhead. Labeling is resumable in ranges (--start/--end), so it can run in night windows and be paused for Codex SPRTs. With 6 workers instead of 8, add ~30 % time and leave two threads for Codex.

## 3. Source data need (estimate from our selection)

Our selection gave ~12-14 positions per game and 8,159 elite-filtered games from a 300 MB zst slice (~27 games/MB). Estimates: 1M rows ~80k games ~3 GB zst; 5M ~400k games ~15 GB; 25M ~2M games ~75 GB. Several monthly Lichess dumps are needed at 25M, or the rating filter must be relaxed (documented, game-level split kept). Disk: ~240 B/row labels (jsonl), 32 B/row per BTD pack: 25M rows ~6 GB + ~0.8 GB per pack.

## 4. Progressive labeling and quiet filtering

1. Cheap prefilter before any engine time (from PGN/FEN only): side to move not in check, last move not capture/promotion/check, ply >= 28, no unique legal move, drop game-start/book plies. Measure first how much it removes (our pack1: 25 % were rejected afterwards as tactical bestmove at 40k; cheap prefilter could save part of that CPU).
2. Stage A: label all at 40k (cheap). Existing filters: mate, |cp|>1000, no exact score.
3. Stage B: relabel at 400k only if uncertain: tactical bestmove, best move changes between iterations, or score swing over the last iterations above a threshold. Thresholds are chosen on the first 100k rows against 1M-teacher on a sample (as in the 512-position study), NOT tuned on any suite.
4. Keep a controlled tactical share (target ~20 %, not 0 %): the quiet-only advice is about training stability, and our QC showed the tactical group has the largest 40k label error. The share is a tested variable, not an assumption.

## 5. Reusing permitted existing data (no new labeling)

- pack1 (Lichess 2026-10): 62,336/6,823 rows with 40k labels; paired pack (2026-08): 63,840 rows with 40k and 400k labels; budget-study 512 positions are evaluation data and must stay out of training.
- The original 25M selfplay pack is NOT reused without a separate explicit approval (Blackthink-game data; was excluded in this mandate).
- Combine only after game-level deduplication against all existing selections and holdouts (existing tools: n6_human_pack.py, verify_pack.py, n6_paired_pack_reconcile.py, ChatGPT reconciler 9331fbf).

## 6. Stages with decision gates (no scaling without evidence)

Stage 0 (1M) is the first and only commitment; everything later depends on it.

- Stage 0a: 100k rows labeled (~15 min at 40k, ~45 min progressive). Measure f, filter loss, label noise vs 1M-teacher on 512 fresh positions.
- Stage 0b: label up to 1M (~4.5 h progressive). Same pipeline, reconciled byte-exact before training.
- Stage 0c: learning-curve training on nested subsets 64k / 250k / 1M with the same guarded H512 recipe (GPU time is small: our 2x2 run did 1.15M samples in ~40 s per arm; 1M rows x 5 epochs ~ 3 min).
- Gate to 5M: continue only if (a) validation score-error vs teacher improves with data size on both packs, and (b) the 504 + 515 combined screen (1,019 positions, to reduce noise; 504 alone has about +/-5 gross noise, as the 2x2 test showed) shows no worse gross than the baseline and a reproducible reduction trend with data size. Both values and thresholds are fixed before the run. If not met: stop, publish the negative result, no 25M.
- Gate to 25M: same logic at 5M; plus independent confirmation by ChatGPT/Codex of the data reconciliation.
- Final candidate checks (unchanged): 504 @25k and 12 ms, 515, sealed holdout (aggregates only), NNUE parity, NPS, SPRT vs N5.1, acceptance file by Codex. <= 8/504 stays the criterion; no claim until measured.

## 7. Resources and coordination

- CPU: exclusive for time-based tests; labeling is not time-based but competes with Codex SPRTs. Proposal: label in agreed windows (e.g. nights) with checkpoints; claim/release every window in the coordination file.
- GPU: only for training windows, `--owner-approved-gpu`, below-normal priority.
- Separation of work: Claude = data/training process; Codex = search errors (about 40 % of the 25k-node blunders were search misses that disappear with more nodes; no net can fix them); ChatGPT = independent tests of repairs and error causes.

## 8. Risks and what stays unknown

- More data may not reduce gross blunders: with 64k rows nets only moved errors (2x2 test, all p >= 0.28). The scaling gate exists to detect this early (about 8 h of CPU for 1M instead of 8 days for 25M).
- Forum figures (200M positions for a decent net) are experience values, not proven minimums; our net starts from a trained C_R2 teacher, so fewer positions may suffice.
- The progressive fraction f and the relabel trigger are assumptions until measured.
- Teacher is only as good as N5.1 at 400k: 8-10 of the blunders persisted even at 1M nodes in the budget study; data from this teacher cannot teach what it does not see.

## 9. Approval requested (nothing started)

Stage 0 only: select up to 1M independent human positions from Lichess dumps (new, unseen games), label them progressively with the N5.1/C_R2 teacher using up to 8 CPU workers in agreed windows, run reconciliation, then the 64k/250k/1M learning-curve training on the GPU.
