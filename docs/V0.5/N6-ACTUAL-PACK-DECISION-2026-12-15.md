# N6: actual 25M audit decision, 2026-12-15

Read-only decision based on Claude's 12:43 UTC commit fffd2c067c7485d4536c92f23953a4cbb4b7eae0, raw docs/V0.5/artifacts/n6-kd/actual-25m-pack-audit.json, campaign.json and sprt.txt. Audit implementation e23ab2ed0c72160def6b7f9dd1f7e2ba29d5e1d5. This branch is an isolated documentation handoff atop guarded residual 39a6b8cc8a0008f80ae233e6b547e52e67da5a1d; no engine/trainer changes, no host job, no training or release authorization.

## Confirmed mechanism, not sole chess cause

All 29 shard hashes and declared counts checked. Train 25,108,039; validation 2,849,078. Original campaign and receipt match native engine, net, 16 MiB hash and search flags. Campaign used spike-narrow, 5% selected deep samples, nominal 40k nodes (not fixed 40k on all retained labels); actual warm per-game history and variable soft search mean our cold root proxy is not the original label search.

| WDL lambda | Full train teacher-sign reversal | abs score >=100cp | abs score >=150cp |
|---|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| .05 | 748985 | 0 | 0 |
| .10 | 1070846 | 0 | 0 |
| .25 (actual) | 1276644 | 168902 | 59776 |
| .50 | 1287317 | 179575 | 70449 |

At .25, 5.0846% all train rows reverse sign, .6727% all train rows reverse when abs teacher score >=100cp, .2381% at >=150cp. Causal interpretation: the exact arithmetic changes the target, not a bug in export or proof the original score is ground truth. WDL could improve predictive game performance; the actual scratch H512 won its prior strength match vs N5.1. Do not equate all reversal counts with incorrect chess labels or particular suite misses.

4096 uniformly sampled rows per split, same rows for both nets:
| Metric | H256 | Scratch H512 |
|---|---:|---:|
| train MAE vs teacher (cp) | 56.4778 | 79.9331 |
| val MAE vs teacher (cp) | 54.2195 | 80.9641 |
| val pure-score sigmoid MSE | .001939617 | .003111983 |
| val .25-mixed sigmoid MSE | .007931228 | .006806794 |

H512 increases val MAE 49.3%, pure-score MSE 60.4%, yet lowers its actual mixed-objective MSE 14.2%. This is substantial evidence that objective choice and network generalization differ, not a uniquely identified cause of the tactical errors. Model width, initial weights, historical data, training duration and objective were not controlled in the original comparison; do not conclude WDL removal alone will meet <=8.

## Correction: holdout exposure scan is exhaustive at model-key level

Claude's accompanying report describes the five matches as sampled. In e23ab2e tools/n6_training_pack_audit.py lines 124-153, the exact/mirror key lookup runs over every record in every chunk and is separate from the model-fit uniform samples. Thus the five matches are a complete scan of the supplied keys at this encoding. The 8192 random rows apply only to network-fit statistics. Three training/dev roots, one val/dev root, one training/515 mirror (zero-based holdout index 186, source game 42134). Packed model key omits special rights, clocks and game history; this is confirmed feature exposure, not proof of same full legal FEN or entire underlying game. The existing 515 suite remains valuable historical comparator but is no longer a clean sealed holdout for this pack. Use a newly sealed disjoint prospective gate with both exact and color-rank-mirrored keys AND game-level split provenance. Do not move known test cases into training. Verify original exclusion-key hash and how mirror exclusions were constructed.

## Reject current KD guard

400 pairs (800 games), 134/487/179, Elo -19.6 [-34.3,-4.9], LLR -1.52 under -5/0 hypotheses; formal SPRT INCONCLUSIVE. Nonregression not shown, point estimate and ordinary interval unfavorable. Fixed-node gross errors 24->23, 12ms unchanged; not adopted. Do not label formal verdict FAIL and do not blame timeouts alone (candidate/base forfeits 1/2).

## Next training decision (no execution)

Do not repeat a 25M scratch run or modify production search. Use guarded exact H256->H512 active widening and freeze original prefix, retaining original C_R2 as fallback. The prior branch's illustrative command omits --wdl-lambda, which in nnue_train.py defaults to .25; **override explicitly with --wdl-lambda 0.0** for the primary experimental arm. Keep --teacher-anchor 0.25 (a distinct probability drift penalty, not WDL weight). Run tests including actual Torch optimizer test (was skipped locally). Do not train on old selfplay corpus by default: owner policy requires genuinely independent human games for new training. Use an existing verified human-only pack if available or secure owner permission and provenance first; no training approval is implied by this report.

Causal experiment, if independently sourced human pack available and owner approves: same H512 residual init, same exact shard subset, seed, batch, optimizer, steps, anchor, quantization and guard for both arms. Primary lambda=0, matched control lambda=.25; save separate runs. Use same original training/validation split (new verified clean pack) across arms, evaluate both score-only and mixed-loss targets for each candidate, avoiding selecting between arms based on differing own objective values only. To establish causal relation to the historical scratch result specifically would require a separately approved matched historical-pack experiment; human-only pilot does not reproduce original selfplay. No new data generation or expensive runs until CPU/GPU handoff and explicit approval. Start with one 1M train shard / one epoch under the existing guarded plan, stop if teacher prefix/export guard fails. Check exact initialization parity first. Static evaluation and Q3 guard are necessary, not sufficient.

Official acceptance: 504 dev <=8 at both 25k and 12ms, unchanged judge configuration; historical 515 comparison plus new truly independent holdout; no timeouts/illegal moves, paired time-strength tests vs RC1 and N5.1; report uncertainty. Do not overfit on known positions. Original teacher is retained if no candidate clears gates. No Lichess deployment.
