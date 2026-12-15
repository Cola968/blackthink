# N6-RC1: paired evaluator-role intervention, 2026-12-15

Diagnostic only — no accepted fix, no production deployment or claims of Elo.

## Provenance and exact design

RC1 source ce2c46a22b145a1c72c045e2d48e13d146b188cf. All original source blobs verified against their Git blob hashes. G++ 14.2, C++20, -O3 -DNDEBUG -pthread, Linux AMD EPYC 9V74, one search thread per process (four independent processes maximum; fixed node comparisons, not time comparisons). Both user-supplied networks verified, no weights committed:
- H256: 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5
- H512: 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9
- Diagnostic executable SHA256 d15d8f9f61deaf3e594122c6d8047c057848bd17a46ac312007a12313fc8b505, pure reference executable SHA256 99fb3401525af8bc7714411efaff9f9ccbc219609e0f74f183f2ca1de6c5b0cd.
- 504 fixed FENs, Hash 128, Move Overhead 0, 25k nodes, fresh search state/TT per position, all standard RC1 defaults. Correction history off. No UCI production option exposed; new diagnostic fields default off.
- In role 1, use alternate net ONLY for RFP eligibility AND the original fail-soft return formula; all remaining main static eval and qsearch use primary. In role 2 use alternate net for raw static main-search eval (RFP/NMP/futility and any enabled static-eval-dependent logic); qsearch and max-ply leaves use primary. Qsearch includes stand-pat cutoffs and is not pure leaf evaluation. Alternate evaluator refreshes independently; overhead is not representative of a production dual-net design. Interleaving different network calibrations in one search can itself change bounds; no statement of intrinsic training root cause from this alone.
- Both mode-0 controls reproduce official RC1 moves 504/504 each. Four same-network intervention arms reproduce all 504 decisions, completed depth, scores, and total nodes (2016/2016 exact). All 5040 searches completed. Standard test_search suite passed.
- Official cache: original 504 suite from prior selectivity branch (SHA256 c915686d0bb8f42457ad8071ae2d602a046fd28fa36f4aa2af783c7c7f390006) plus official-new-source.jsonl (SHA256 3a0cb890300b465a7b2da24fbb6f6a5cde4f7fe5607a7e179ee66fb4099ed70f) from 80ae0139fe9412767f0a800c5a63c0afc74ebc96. Verify FEN and reference cp; cache disagreements on gross flag abort. The official definition is judge reference >= -150 and loss >= 150 cp: when reference < -150 a move cannot be gross by definition. Otherwise unknown new moves remain unknown. No newly run SF19 judge, no substitution of SF11. Report does not imply unknowns are correct.

## Results: 25k nodes
| Primary QSearch | RFP/main static net | Mode | Changed moves | Confirmed saved/new vs same primary | Known gross | Unknown | Possible gross |
|---|---|---|---:|---:|---:|---:|---:|
| H256 | H256 | control | 0 | 0/0 | 18 | 0 | 18 |
| H512 | H512 | control | 0 | 0/0 | 24 | 0 | 24 |
| H512 | H256 | RFP only | 68 | 3/2 | 20 | 22 | 20–42 |
| H512 | H256 | main static | 86 | 4/3 | 15 | 40 | 15–55 |
| H256 | H512 | RFP only | 96 | 3/5 | 15 | 51 | 15–66 |
| H256 | H512 | main static | 100 | 3/4 | 13 | 59 | 13–72 |

All arms fail the <=8/504 quality gate on known lower bounds alone. Changing static main eval can materially affect decisions even with the primary qsearch evaluator fixed. RFP-only switch is a weaker rescue on H512; neither is a sufficient fix. Do not select or deploy hybrid nets based on these results.

## Independent nonselective depth 1–3 reference

66 FENs = union of both nets' 33 officially gross cases and 33 distinct nongross controls, same category and nearest official reference cp (then index distance). Each legal root move scored separately, full window, exact alpha-beta, with NO TT, LMR, RFP, NMP, extensions, history or QSearch. Raw child NNUE, rule-aware depth1, depth2 and depth3 recorded. Root child incremental accumulator vs scalar refresh checked per move (1923 per net, 3846 matches). Fresh positions; full histories not used; no repetition possible along a 3-ply path. Horizon eval in check is raw and may be unreliable; this is intentionally a diagnostic, not a practical engine.
- 15 H512-only gross cases: H256 prefers the official nongross H256 move over the H512 gross move on 11/15 raw child scores and 14/15 at depth 3; H512 prefers it in 8/15 raw and 9/15 d3. Median good-minus-bad raw/d3 H256 +38/+70 cp, H512 +12/+48 cp.
- Nine H256-only gross cases: H512 prefers the official nongross H512 move on 7/9 raw and 7/9 d3; H256 4/9 raw, 5/9 d3 (one tie). This suggests differential evaluation effects without heuristic pruning, not a universal H512 raw bias. A shallow exact ranking is not ground truth and these groups are selected on observed errors.
- Nine common gross cases: the union of both pure d3 best-move sets offers a third unjudged move on 8/9 cases. Combining crossed-role root decisions also offers new candidates on the remaining case 251. These are candidates, not verified fixes. Three agree on a new pure move across both nets (49,212,467; 251 agrees on an already gross move). See pure-summary.json and common-priority-summary.json for exact moves.
- 18 unique priority FEN/move pairs across the nine common gross cases are ready for original Windows SF19 500k forced scoring: common-priority-pending.jsonl. All 116 unknown cross-role pairs in official-pending.jsonl. Since each mixed arm fails even its known lower bound, do NOT waste the official judge on every mixed candidate now; prioritize the 18 common-case pairs and then trace only confirmed nongross alternatives.

## Reproduce

From repository root, exact weights supplied independently:
```sh
g++ -std=c++20 -O3 -DNDEBUG -pthread -Isrc tools/n6_eval_role_screen.cpp src/{position,movegen,eval,evaluator,nnue,sha256,search,see,tt}.cpp -o role-screen
bash diagnostics/n6-eval-role/run.sh /path/H256.bnn /path/H512.bnn diagnostics/n6-eval-role/suite.tsv diagnostics/n6-eval-role/runs 2
python3 diagnostics/n6-eval-role/summarize.py
g++ -std=c++20 -O3 -DNDEBUG -pthread -Isrc tools/n6_pure_root.cpp src/{position,movegen,eval,evaluator,nnue,sha256}.cpp -o pure-root
./pure-root /path/H256.bnn diagnostics/n6-eval-role/pure-suite.tsv H256 > diagnostics/n6-eval-role/pure256.tsv
./pure-root /path/H512.bnn diagnostics/n6-eval-role/pure-suite.tsv H512 > diagnostics/n6-eval-role/pure512.tsv
python3 diagnostics/n6-eval-role/summarize_pure.py
python3 diagnostics/n6-eval-role/priority.py
```

No merge or live change. The 504 dev set is not a holdout. Require original official judge, independent holdout, fixed-time validation and paired SPRT before production.
