# N6: training labels / checkpoint / exported network / inference forensic audit
2026-12-15. Isolated diagnostic branch; does not change search, trainer, release, or Lichess settings.

## Scope and pinned evidence
Exact user-supplied H256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`; H512 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`. Both BT-A2, 6144 features, output bucket scheme 1, same SCReLU, QA255 QB64 SCALE400.
Original BTNN payload-header checksums verified. H256 embedded pack provenance `5fa445beee043423877e444fb0f469178e0703ebcb71cb88e8ae6163ac92fece`, H512 `d98ff8ffc709a694f76441ad072941676abcbee8fa02f97d62c9fc0036c9b02f`. They bind DIFFERENT claimed pack manifests, not a controlled width-only ablation. Actual pack manifests not available to verify claims. Exact files read (Git blob hashes verified): RC1 evaluator/kernel at 8fdd572d0166920989863de91592b1658578af4a; comparator sources byte-identical to current local evaluator/kernel; trainer/export/datagen sources at 706f2d9450c803a3f8358134b798df51592fafe1; dated 25M operations docs at dcabb367f01f0c101f8c20c615a5a302713a9cae. Actual training executable/commit/config still unverified; don't infer exact 25M settings from tool defaults. Scratch environment NumPy available, PyTorch absent; no GPU/host work started.
 
## 1. Inference gate: PASS, 50,906 comparisons
Compiled C++20 GCC 14.2 -O3 -march=native -pthread, AVX2 available and enabled. Both networks computed 25,453 records on same corpus: 509 roots (504 dev + 5 special legal rule positions), 13,984 legal children, 509 restored roots, 481 null positions, 4,985 deterministic path steps and 4,985 reverse unwinds. This is number of evaluations, not unique FENs. C++ incremental/Finny evaluation, bitwise full accumulator refresh, scalar score and AVX2 score all agree. Independent NumPy reference builds a BTDATA1 record from FEN, decodes it without C++ or PyTorch, derives feature/king/output buckets, accumulates in int64, SCReLU, exact truncation. 0 score mismatches and 0 color-rank reversal mismatches on both. All eight output buckets covered. Hashes of full traces in h*-parity.json. Compact checkpoint-input TSVs contain 509 roots and 48 labeled child cases only; regenerate full traces with runner. This excludes a general integer inference/STM/sign/accumulator/AVX2 defect on tested paths. It does NOT prove original floating checkpoint or training labels correct, nor absolute absence of arbitrary corner cases.

Weight summaries: H256 maximum abs output weight 124; H512 13. H512 shows 38.40% nonpositive and 0.941% upper-saturated activations vs H256 27.73% and 0.017%; these are descriptive corpus measures, not proof of dead neurons, bad scaling, or training failure. Accumulator bounds safe (9188/6504 vs int16 limit32767). H512 has greater raw root score dispersion (372cp SD vs 283cp). Raw static vs searched SF19 root MAE 201.15 vs 177.21cp is descriptive only; static vs searched values are not interchangeable.

## 2. Teacher-label counterfactual, not recovered campaign labels
24 discordant gross cases (15 H512-only, 9 H256-only) from official paired 504 adjudications. For each, the officially nongross and gross selected move's child is evaluated independently in RC1 search with H256, cold 128MB TT, one thread, original parent key as minimal history, budgets 7k/20k/40k/100k, 192 runs. Same network as known N5.1 teacher, but actual generation binary, flags, warm TT, game context, label filtering and exact budget unverified. It is an intentionally controlled proxy, not an actual training record. Use parent-perspective gap = child bad STM score - child good STM score. Positive favors good. No new Stockfish labels; reuse officially adjudicated move pairs.

| Method | H512-only 15: correct / wrong / tie | H256-only 9: correct / wrong / tie |
|---|---:|---:|
| H256 exported raw | 11/4/0 | 4/5/0 |
| H512 exported raw | 8/7/0 | 7/2/0 |
| H256 unpruned d3 | 14/1/0 | 5/3/1 |
| H512 unpruned d3 | 9/6/0 | 7/2/0 |
| H256 proxy 7k | 12/3/0 | 2/7/0 |
| H256 proxy 20k | 15/0/0 | 4/4/1 |
| H256 proxy 40k | 13/1/1 | 6/3/0 |
| H256 proxy 100k | 13/1/1 | 5/3/1 |

In 6 of 7 H512 raw wrong cases, even 7k H256 proxy ranks good above bad (only 420 overlaps the wrong set); 20k 15/15. Reject the strong claim that this proxy necessarily teaches all actual bad choices. The true upstream labels remain UNKNOWN. Consistent with loss of learned discrimination through scratch training/generalization, dataset coverage/label noise, objective mismatch or checkpoint/export quantisation; no unique cause proven. Some H256-only cases are improved by H512, not universal H512 inferiority. Case-selected results are biased; neither 24 cases nor 504 are independent holdout.

## 3. Active expansion gate: PASS, exact same proposed initialization
Rebuilt using `tools/n6_active_warmstart.py` from 75696125b605a53aab809f25ad0a0b696e18a859, seed6, pair weight4, H512. Output SHA256 **ccffd769f187f7aad0f410651836e655d8cffc668a24acd2b7937576f9b563eb**, same as previous plan. Exact preserved H256 feature weights/bias, both perspective head halves and output bias; added 128 duplicate pairs with equal activations and opposite nonzero output weights. All 25,453 scores and refreshes equal H256 baseline; no training was performed. Also ordinary zero-head widening control passed. This proves extra channels/width alone cannot cause the ranking regression; it does not prove a future trained residual will meet quality. Guard every exported checkpoint with n6_training_widening_check.py; if frozen prefix drifts, reject. Scratch H512 is not frozen-prefix teacher (as expected).
 
## 4. Audit real labels and floating checkpoint (blocked here, runnable on owner host)
Original H512 pack manifest whose raw SHA256 equals d98ff8ffc709a694f76441ad072941676abcbee8fa02f97d62c9fc0036c9b02f, actual shard files, exact run config + pick of best.pt/checkpoint.pt used in export, Q3 JSON, campaign config/teacher binary/hash, raw game receipts are missing here. Library search only found two copies of exported H512. Network weights alone cannot reveal original training labels/float weights. Do not start a new 25M run merely to compensate for missing evidence.

Read-only pack scanner `tools/n6_training_pack_audit.py`: checks actual pack manifest against BTNN provenance, all declared shard SHA256/lengths, exact/mirrored network-key matches against dev roots, paired child probes and optionally external holdout root keys. Samples 4096 per split without replacement, deterministic seed, evals both networks on identical actual records, compares to stored score/WDL; reports actual score distributions/label-perspective/sample details. Synthetic three-record test passes signed negative/positive label decoding, exact/mirror exposure, sampling and wrong provenance rejection. No real-data result asserted. Pack record omits castle/EP/rule50/history: key absence cannot establish game-level independence, key match is exposure not necessarily identical full FEN. Need original trajectory/game IDs and exclusion manifest to prove split isolation.
 
Read-only float checker `tools/n6_training_checkpoint_audit.py`: run with original trainer checkout and trusted own checkpoint (torch.load weights_only=True); refuses residual mode/wrong architecture/pack provenance. Compares every requantized tensor to original BTNN; mismatch means wrong checkpoint or exporter (find exact source before interpreting). On same 509 roots/48 child positions checks original float, QAT export grid, integer and C++ outputs; reports pair sign changes and <=1.1cp grid gate. Script syntax checked; actual PyTorch checkpoint execution blocked here (no torch/checkpoint). QAT/plain difference may be legitimate training grid effect; grid/int gap >1.1cp indicates implementation/quantization fidelity problem.

### Commands (on host, only read original files; no CUDA/training)
```sh
# Compile same source comparator (or use supplied compact checkpoint TSV).
g++ -std=c++20 -O3 -march=native -pthread -Isrc tools/n6_training_eval_probe.cpp src/{position,movegen,eval,evaluator,nnue,sha256}.cpp -o training-eval-probe
D=diagnostics/n6-training-pipeline
./training-eval-probe "$H512" "$D/corpus.tsv" H512 > h512-full-probe.tsv
python tools/n6_training_reference.py "$H512" h512-full-probe.tsv h512-parity.json
# Host: 25M real pack, exact filepath of deployed nets; optionally add --holdout-csv PATH.
python tools/n6_training_pack_audit.py --pack "$PACK25M" --h512 "$H512" --h256 "$H256" --suite "diagnostics/n6-eval-role/suite.tsv" --teacher-probe "$D/teacher-replay.tsv" --out actual-pack-audit.json
python tools/n6_training_checkpoint_audit.py --run "$RUN25M" --checkpoint "$EXPORTED_CHECKPOINT" --trainer-dir "$ORIGINAL_TRAINER_TOOLS" --net "$H512" --probe "$D/h512-checkpoint-input.tsv" --cases "$D/teacher-cases.tsv" --out actual-checkpoint-audit.json
python tools/n6_training_widening_check.py --teacher "$H256" --candidate "$NEW_EXPORTED_NET" --out prefix-check.json
```
For a full label-quality investigation, audit a deterministic provenance-bound sample of actual human training rows/validation rows, original full FEN/history and deeper independent adjudication; no training on dev/holdout. If original float already ranks wrongly, prioritize supervision/generalization; if float/grid correct but exported integer reverses, fix quantization/export; if actual stored labels rank incorrectly against independent deeper labels, repair data supervision. Use same pack and sample count for H256 vs H512 scratch vs frozen-prefix extension before scaling.

No release changes. Independent official judge / time gate / holdout / SPRT still required. 
