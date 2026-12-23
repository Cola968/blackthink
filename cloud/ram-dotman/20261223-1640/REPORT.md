# Blackthink cloud engineering evidence — 2026-12-23 16:40 CET

No production Champion weights or sealed historical holdout inventory were available. All search experiments below are research with classical or synthetic evaluation, not a Champion-calibrated Elo claim. No release or promotion. New 220,102 candidate positions remain quarantined for training until historical holdout exclusion checks.

## CTEST-20261223-02 — ACCEPT technical baseline
Repository branch ram-dotman/kaggle-cloud-20261223 at 7f048d273012f400b7ddb1e676c792e1ad295cc5. Clean tracked worktree. GitHub Codespace 2 logical CPUs, Xeon Platinum 8370C @2.80GHz, AVX2, 7.8 GiB; GCC 13.3.0, CMake 3.28.3, Python 3.14.2. Installed isolated python-chess 1.999 (chess 1.11.2), NumPy 2.5.5, torch 2.16.0+cpu. Both Python3_EXECUTABLE and BT_PYTHON point to the venv. Standard Release CMake build with -j2. CTest -V --output-on-failure --timeout 1200 -j1, BT_ENGINE defined, OMP_NUM_THREADS=2 MKL_NUM_THREADS=2.
Initial 11/19 CTest report had 8 failed entries and a potentially dependency-skipped trainer. Second full run after dependency install: **19/19**, exit status 0, real 280.94 seconds, no reported skip, 19 actual trainer subtests, 12 SPRT subtests, 2 native datagen subtests. No source/test changes. Remote log SHA-256 5cee22ab2e8ea416d003cf3345cf5672dd03ff7058d3ad3e0343b53e5de2286a2 (observed terminal; raw log retained in stopped Codespace). Explicitly stopped after completion.
| Suite | seconds | result |
|---|---:|---|
| n6_native_data | 0.22 | PASS |
| n6_replay_parity | 1.52 | recovered |
| n6_supervisor | 1.11 | recovered |
| n6_stream_data | 0.25 | recovered |
| n6_pure_relabel_pack | 0.17 | recovered |
| n6_widen | 5.13 | recovered |
| perft | 0.18 | PASS |
| search | 7.57 | PASS |
| threat_v2 | 0.01 | PASS |
| n6_search | 0.14 | PASS |
| n5_search_context | 0.01 | PASS |
| futility_check | 0.02 | PASS |
| uci | 2.86 | PASS |
| see | 1.18 | recovered |
| sprt | 33.73 | recovered |
| nnue | 113.33 | PASS |
| nnue_kb | 0.60 | PASS |
| nnue_train | 105.29 | PASS |
| nnue_datagen_native | 7.61 | recovered |

## TEACHER-REF-20261223-02 — promising label-quality signal; INCONCLUSIVE for strength
Private Kaggle version 387027793; 128 reserve positions, 72 valid at 200k reference, 67 valid jointly at all depths. 67 matched positions: 2.5k/10k/40k nodes vs 200k reference MAE 50.5373/33.7910/25.7463 cp, RMSE 108.4511/87.3008/62.7274 cp, bestmove disagreement 29/25/20, +/-50cp class disagreement 6/4/1, sign disagreement 3/0/1. This is 49.05% relative MAE reduction for 40k vs 2.5k in the matched subset only. 200k reference is not ground truth. Pairwise valid n=68/71/70; depth valid total=75/77/71. Wall for 128 each 0.483/0.813/2.311 s, completed-iteration nodes 214026/945585/3698132. Reference 5.9538 s, 18,401,724 nodes. No overlap detected for four repaired packs against reserve, legacy holdout inventory unavailable. Further diagnostic planned on missing/invalid labels and matched-node adaptive vs random control; no holdout or reference training/tuning. Relabel report SHA256 2a4fa31a6b53ac91bf84e4f7b3f970c7a157d6ad7e202621bcb084fce4289067.

## Search candidate registry
See feature-results.csv and feature-results.json (nine candidates). TTQuietHist 128 games 47W/30D/46L/5 censored, paired CI spans neutral. Five capped games reached 300 plies, nonterminal legal positions; no crash or confirmed adjudication; censoring bounds retained. Decision INCONCLUSIVE, deferred not abandoned.
SEE reuse 168 matched searches exact depth/node/score/move/PV parity; paired median NPS classical -5.092% [-17.853,+3.154], synthetic A3 H512 +5.755% [-7.662,+11.880]. Intervals include zero; INCONCLUSIVE, no time-controlled strength claim. See aggregate report and activation receipts.
Adaptive Aspiration initial 32 games 13W/6D/13L, wide 95% score interval 39.1–60.9%; independent follow-up underway. Next: longer paired screening on fresh openings, then Lazy/SEE, Pawn/Capture history, History Check Exemption, NNUE Push Guard, Staged Picker. Production evaluation needs verified actual Champion network and stable timed hardware; independent repeats essential.

## GPU profiler — QUEUED, not training
Private Kaggle notebook Blackthink Private Dual T4 Profiling; owner-only, T4 x2, internet off, source and approved 600-game pilot output. 360-second bounded profile of parallel/solo, differing batch sizes, CPU thread counts, decoding/cache, no checkpoint export. GPU quota 00:03/30h displayed before submission. No measured profile result yet. Technical probe uses only earlier pilot, not quarantined positions. No costs, no local PC.

## CircleCI
Free private CI configuration draft attached as an inert file, not active on main or this branch. Need account and selected-repository app approval, then bounded tests only under provider terms. Do not install broad access. Datalore/Deepnote pending. Cloud compute priorities are actual engine and teacher progress, not registration.
