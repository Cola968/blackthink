# N6 common-miss causal replay — 2026-12-15

## Scope and reproducibility

Offline single-thread diagnosis only. Base RC1 ce2c46a22b145a1c72c045e2d48e13d146b188cf; parent diagnostics commit 97597c28fef5011a1cbab6aa259a7f0b4a0c44d8. No release defaults, training, live bot, or Claude/Codex branch changes. Exact H256 C_R2-calibrated.bnn SHA256 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5; H512 scratch-25m SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9. Linux separately built SF11 from official-stockfish/Stockfish sf_11 commit c3483fa9a7d7c0ffa9fcc32b467ca844cfb63790 (GCC 14.2, make -j3 build ARCH=x86-64-bmi2 COMP=gcc), SHA256 65213534a13629c0ac43bbd458d3af32096d11f08261e1c8d5ad98bbf30386bc. No SF source or binary is included here. The exact existing SF19 Windows judge cannot execute here; **SF11 is a supplemental independent judge, not the official quality gate.** Scores are from the last unmarked completed info line matching bestmove; different engine depths and selective searches mean not mathematical minimax bounds.

90 SF11 searches (45 at each budget; 1M and 5M nodes), 1 thread, hash64 MB, fresh ucinewgame. All nine unrestricted reference moves stable. Cases 209, 251, 442 and 466 are especially informative; inspect summary.json for gross threshold (ref >= -150 and loss >= 150) and all results; not all nine original official misses replicate at both SF11 budgets. Independent judge losses are not interchangeable with engine eval scores. Raw SF11 output with completed PVs is in sf11-{1m,5m}.jsonl.

## Experiments and concrete findings

162 root search runs, 18/18 no_trace vs enabled trace parity (move, depth, score, nodes), 18/18 original baseline move parity. Oracle first and root-only target LMR removal at 25k fail to select independent reference in **all 9 H512 cases**. At the original completed depth (2M cap for forced moves), H512 ranks reference below old move in 9/9, median -35 cp; H256 in 6/9, two ties, one positive, median -7 cp. Forced selective scores are not truly exact minimax. This rules out root move order and root LMR as sufficient isolated corrections on these H512 cases, not inner search or evaluation.

48 child probes (free, forced original PV reply, forced SF11 reply). Key witness case 251 H512:
- FEN in cases.tsv. Old e6b3 at forced root depth7 gives -119, PV c2b3. At the reached child independently searched to depth6 (retaining root key), correct opponent reply d1d8 gives +230, c2b3 forced gives +119. Same network, differently reached search context. Case 442 H512 old c5c4 similarly overlooks a4e8 (+112 at depth8 forced vs original a4b5 +53 free).
- 176 forced-root one-factor runs across four cases, both nets, all at the requested completed depth. 16/16 base depth/score/node parity with root trace forced runs. Case 251 H512 normal old -119 vs reference d8c8 -251. RFP-off changes old to -230 and leaves reference -251. LMR-off: old -230, reference -45. Main SEE-off: old -119, reference -3. QSEE-off: same -119, -3. Single-depth (no previous ID/aspiration): -230, -87. No-asp alone does not change this case. Thus inner search selectivity causally changes the ranking; a pure evaluation/training-only claim is not supported. These independent interventions do NOT uniquely identify the first bad pruning decision; a single-depth test also removes prior iteration history.
- 180 unrestricted 25k searches across 9 cases / 2 nets / 10 arms. 18/18 base move/depth/score/node parity. Main SEE off **and** QSEE off individually select d8c8 in case 251 in both nets at the original 25k budget. H256 RFP off also selects d8c8. H512 RFP off selects different old move e6c4 (SF11 still gross). H512 LMR off alone fails to select the target at 25k; forced-depth success does not imply budget success. Global pruning removal also changes other moves and cannot be adopted without full screen and independent validation. This is a real case-level counterfactual rescue, not a population-wide fix.

## How to reproduce

Build each standalone C++ runner from root; source includes default-disabled diagnostic-only switches. Example:
```bash
g++ -std=c++20 -O3 -march=x86-64-v3 -pthread -Isrc tools/n6_common_free.cpp src/{search,eval,evaluator,nnue,position,movegen,tt,see,sha256}.cpp -o common-free
./common-free /path/H512.bnn H512 diagnostics/n6-common-replay/cases.tsv > free512.tsv
```
Other C++ runners: n6_common_root_trace.cpp (net label cases.tsv output-prefix), n6_common_reply_probe.cpp (net label reply512-cases.tsv), n6_common_mechanism.cpp (net label mechanism512-cases.tsv), n6_common_narrow.cpp (same args as free). For root trace, reproduce full events and curves; the committed completed-events extracts contain all base 25k root attempts at each final completed depth. Run analyze.py after reproducing the full events. Full generated event SHA256: h256 c3aff464bfc26f79196cf2940291dc659d7f8e74200e8184b074a36296740fdf; h512 045e2eee8c061b1f6529017fb70010409fb9e32f8ce09368fb0a98bb45290876. Curves include runtime/NPS, which vary by machine.
```bash
python tools/n6_common_judge.py --engine /path/stockfish11 --nodes 1000000 --hash 64 --out sf11-1m.jsonl
python tools/n6_common_judge.py --engine /path/stockfish11 --nodes 5000000 --hash 64 --out sf11-5m.jsonl
```

## Handoff / gates

Run the exact existing SF19 judge on parent diagnostic common-priority-pending.jsonl (18 pairs) and extra-official-pending.jsonl (5 new independent references), including case 251 d8c8. Compare against frozen official configuration, especially mate handling, threads, nodes, hash and reference. No result from SF11 can update official 504 counts. Trace the first divergent inner SEE/LMR/RFP event in case 251 under a replay of the exact root path; narrower generic guard candidates only after case-level and full budget validation. Do not select variants on nine known failures and call that holdout; screen the unchanged 504, report new gross misses as well as rescues, then independent 515/holdout and SPRT. 

## Narrow candidate: checking-capture exemption at qsearch SEE only

126 additional 25k runs across nine cases / two nets / seven arms. The prior broad SEE-off rescue reproduces with narrower **qchecks** (allow SEE-negative checking captures into qsearch; delta pruning is unmodified) in BOTH nets. The doubled main SEE margins also select d8c8 in both nets. The negative qSEE margin alone (-50/-100/-200) selects d8c8 for H256 but not H512. Narrow guard is diagnostic-only; the previous code comments say a broader checking-capture exemption cost +21% nodes in an earlier measurement, not a new speed measurement here.

Full 504 screen at 25k on both nets (1008 searches), exact frozen suite:
- H256: 17 moves changed. Baseline 18 gross; 16 known gross + 10 unknown, official range 16–26. Cached official rescue case 20; no known regressions. Case 251 among unknown former gross.
- H512: 18 moves changed. Baseline 24 gross; 22 known gross + 7 unknown, official range 22–29. Cached official rescue 180, new gross 62; former gross 149 and 251 await official judging.
- 15 distinct unknown FEN/move pairs across both arms (qchecks-504-pending.jsonl); official SF19 results required. No claim of reaching 8/504 or even net improvement. Do not merge candidate; assess new regression 62, and compare time-based and SPRT only if official results justify it. Both engines independently select d8c8 at case 251 in the full-screen run (not merely in the nine-case test).
- Exact command after building n6_common_narrow.cpp as above:
```bash
./common-narrow /path/H512.bnn H512 diagnostics/n6-eval-role/suite.tsv qchecks > diagnostics/n6-common-replay/qchecks-504-h512.tsv
./common-narrow /path/H256.bnn H256 diagnostics/n6-eval-role/suite.tsv qchecks > diagnostics/n6-common-replay/qchecks-504-h256.tsv
python diagnostics/n6-common-replay/summarize_screen.py
```
The 'target' column in 504 runs is merely the suite's first baseline move; no oracle ordering/forcing. Runner SHA256 11f4a7db41e79826fd321addff8c445a888ce9418171360387ba6b1e1e5b7a1f. Baseline cache reuse exactly as previous report.
