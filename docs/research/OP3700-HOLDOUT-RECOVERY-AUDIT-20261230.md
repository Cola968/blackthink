# OP3700 holdout recovery audit, 30 December 2026

Status: **BLOCKED_FULL_HISTORICAL_CLEARANCE**. All 2,744,065 verified own G3-E04 selfplay rows are quarantine-only. No training, released data, main or Champion change.

## Provenance
- The original `bt-canon-1` manifest (commit `8f4f6dd4d44cad9e86868fb6b72f8fb9e12c93f2`, `docs/holdout/20261223/manifest.json`) explicitly lists the **independent test set of 2026-12-23 (unfinished)** among missing local sets. The date-matching branch is therefore not the missing set itself. It provides only committed A/B identities; cannot substitute for the unidentified test set.
- Claude's private handover issue #57 comment 8181234511 states tier C includes sealed600, exclude-keys, positions512, sealed label set, label study, endgame suite, openings files and 143,271 evaluation games in 271 files. Reported exclusions are complete only for extant files; the public UHO, historical no-longer-stored PGNs and unidentified Dec23 set remain missing. The update 8201367289 plus 8215083359 supplies later match trajectories and the final calibration PGN. Parent calibration audit 8215468968 verified all 512 games, 53,916 canonical EVAL_ONLY keys; 179 overlap, 3 already diagnostic, combined 3,006 exact row exclusions. These do not resolve missing historical sources.
- Official [Stockfish books manifest](https://github.com/official-stockfish/books/blob/221d01bda37e5378544665be046ba9bfe78ff30a/books.json) identifies `UHO_Lichess_4852_v1.epd`: 2,632,036 positions, 1,457,270 white STM, 1,174,766 black STM, depth 2–16, SRI `QHAU1P3LurcJr7UTRI7HZCVFsoYBWC3OTsBqZY/FfQA6VQo3MmECWtByB4gVACW5`. This is a plausible precise match for Claude's 2.6M UHO reference, but only historical filename/hash can prove equivalence. Public EPD endpoints are suitable solely for independent exclusions; no labels and no original game trajectories implied. Pinned ZIP: https://raw.githubusercontent.com/official-stockfish/books/221d01bda37e5378544665be046ba9bfe78ff30a/UHO_Lichess_4852_v1.epd.zip . No actual UHO byte or crossjoin claim yet.

## Checkpoint contract
Private existing draft assets documented in #57 comment 8201742591: optimizer step12000 SHA256 `21ea5c45ecd92926468eabc1a18aecfb4b7bd49bae7762ccb19b7ec6f35b1a94`, final EMA step12948 SHA256 `2adf6badde62b7227df50bf4ec81b06734d344b949e7ecfc352cce7c908a84bb`, config `44228c0cc633509a44227d47b159b57f1327e98116f9f2cff3149385a170b05d`, trainer ZIP `11b42c4c2462500f920ec4add7f85106af0502bdbd72c440def1bdc2dbe5a6c2` and README `6394b1131439b09e614f3b7a7e4f62ae7b944ec99d9a97d8b809e5072a1e808a`. Optimizer state at 12000 is not the final step12948 optimizer; Claude reports no latter exists. For equal comparative future training, verified final EMA with **fresh identical optimizer** across arms would be a scientifically distinct warm start, not exact resume. Require actual bytes, safe weights-only load, finite tensors, architecture, trainer and exporter compatibility, and parity with neuron-permuted deployed G3-E04 before use. Current child executor read-only, file materialization requested of parent. No actual tensor or parity claim yet.

## Remaining gate
1. Verify pinned UHO bytes against official metadata and exact historical identity, process every legal EPD row to network canonical orbit, holdout-only and read-only snapshot crossjoin. Deduplicate and union with current protected set without altering active production. Record verified count, hash, failures, coverage and intersection counts. If only endpoints, say only endpoints.
2. Locate an exact manifest/file identity for the Dec23 independent set; no reconstruction from dates/metadata, no claiming it was empty. Locate missing historical match PGNs in approved private cloud/backup artifacts; if absent, state hard blocker. No local computer usage or test-position exposure.
3. Secure new diagnostic trajectories, union calibration+known historical exclusions, recheck all quarantine after production. If provenance of any protected category remains unavailable, do not release or train. Owner may choose explicitly prospective research protocol only if all applicable gates actually pass; no blanket waiver.

Read-only audit, €0.

## Actual exact known-scope removal census (original snapshot)
CPU8, read-only, SHA256 and length checked every original verified BTD shard up to wave 151. Parsed 2,744,065 <Q16shBBI records. Expanded 3,006 canonical exclusions (combined diagnostic and calibration, SHA256 a125b19f3d5e9984db433399ec08a95c8ddaa9cd00cce366d7459ea43c9bba46) to their four raw board-key symmetry representatives, comparing every row's occupancy+pieces+STM bytes. All 3,006 exact orbits hit once, 900 distinct game IDs affected. Prospective remainder 2,741,059 known-scope only; no file/DB writes or training.

| Partition | Input | Exclude | Remaining |
|---|---:|---:|---:|
| Train 10k end | 670639 | 1793 | 668846 |
| Train 10k mid | 1062361 | 80 | 1062281 |
| Val 10k end | 6811 | 31 | 6780 |
| Val 10k mid | 10736 | 0 | 10736 |
| Train 20k end | 367892 | 1047 | 366845 |
| Train 20k mid | 614307 | 43 | 614264 |
| Val 20k end | 4126 | 12 | 4114 |
| Val 20k mid | 7193 | 0 | 7193 |

10k total exclusions 1,904; 20k exclusions 1,102. Existing immutable snapshot is unchanged; future actual filtered copies require stable full holdout manifest and postproduction union. The census alone does not close missing historical coverage.

## Further actual verification
- Full-game sensitivity: all 900 affected GIDs contribute 82,511 retained rows, giving hypothetical known-scope-only remainder 2,661,554 if every position from those source games is withheld. This is stricter than exact row exclusion and avoids outcome/trajectory correlation; no physical removal yet.
- UHO actual downloaded official ZIP validated: SHA256 4e298f11e8acfa106babe02968f2e61582145e7874c59284690b20b9650e0e07, one member UHO_Lichess_4852_v1.epd, decompressed SHA256 7a7f6470615a69c6cf23d565417701d38732876f480af90d67b42abade35644a. Streamed every line; SHA384 base64 QHAU1P3LurcJr7UTRI7HZCVFsoYBWC3OTsBqZY/FfQA6VQo3MmECWtByB4gVACW5 equals official SRI exactly. STM count exactly 1,457,270 white +1,174,766 black =2,632,036. No label use; exact board orbit replay/crossjoin pending root. Still verify exact historical book identity.
- Checkpoint materialized by root: actual ZIP CRC and safe nonexecuting pickletools restricted symbolic interpreter verification on CPU8. Only three symbol names, Torch FloatStorage, _rebuild_tensor_v2 and OrderedDict; no pickle globals executed. Direct read of f32 storages (little endian), bounds, shape and finiteness. All nine model tensors in both, all nine step12000 EMA match BT-A4 H768 config (6144x768 feature transform, 768x768 factorizer, bias768, 8 output buckets, exact remaining shapes). Optimizer full nine parameter states, all exact step12000, exp_avg finite, exp_avg_sq finite nonnegative and equal shapes; AdamW LR5.43904991182431e-6, betas .9/.999, fused=true. Final EMA is model/hidden/step only, step12948, no optimizer, all nine final vs prior EMA tensor hashes differ. Source trainer `--init` safe weights_only loads model and fresh optimizer; resume separate full state. Functional export/eval parity and actual torch load remain open: no PyTorch present in attached child executor after reset, and no training or install undertaken. Static integrity PASS, functional compatibility not established.

## Actual final EMA-to-frozen-BNN exact export proof
CPU8 bounded run independently executed EXIT0 in 0.536s, no Torch or pickle execution, no writes. Code [verify_g3_export_numpy.py](../../tools/ram72/night/verify_g3_export_numpy.py), pinned commit bba7d672af2d6564fae730068824ce735bb04840. Read-only static symbolic pickle decoding and NumPy exactly reproduced own trainer FT+b0+w1 quantization. Finalizer's common 384 product-neuron-pair permutation inferred via exact signatures across quantized feature transformer, bias and all layer-one columns; every original pair matched exactly once. Verified every element after permutation, reconstructed complete file including unchanged float32 b1/w2/b2/w3/b3, header and payload SHA. Exact output equals frozen G3-E04 BNN **byte-for-byte**.
- 9,572,432 bytes; SHA256 `73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1`.
- Payload SHA256 `7a42a96d5248db346f4ca1f9ac31a5d394a5139534a8f3c2012e14a0620aaa61`.
- Recovered 384 pair order u16 SHA256 `301b77fa0698d82d5b60ccae9fb2a245421486096bf59215bef18a54cab42560`; zero unchanged pair indices.
- This proves quantized/deployed function identity of the final EMA12948 and frozen G3-E04 BNN without the original activity-based ordering inputs; it does not independently recover why that permutation was chosen. Actual Torch runtime, optimizer resume and training execution remain untested. Exact deployed parity PASS; historical holdout clearance remains blocked.
