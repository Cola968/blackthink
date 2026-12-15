# N6 common-9 gross cases: SF19 judging of ChatGPT's 18 pairs and cause analysis (Claude, 2026-12-15)

Input: `chatgpt/n6-eval-role-isolation-20261215`, `common-priority-pending.jsonl` (18 FEN/move pairs). Judge: original Stockfish 19 (sha 45bc8e49…), 1 thread, 128 MB, `go nodes 500000`, forced (`searchmoves`) and unrestricted, official rule (reference ≥ −150 and loss ≥ 150 cp ⇒ gross, reference from the official cache). Raw: `artifacts/n6-common9/judged18.jsonl`, scripts `judge18.py`, `probe.py`.

## Judged pairs
| idx | move | forced cp | ref | verdict |
|---|---|---:|---:|---|
| 49 | b8d7 | −257 | −65 | gross (free best h7h5 −69) |
| 169 | f3d4 / g4g5 | 315 / 82 | 324 | ok / gross (free best g2g3 378) |
| 196 | d3c3 / d3d2 / f3e5 / f3d4 | 388 / 198 / 247 / 76 | 329 | ok / ok / ok / gross |
| 209 | g5d2 / h3h6 | −98 / −535 | −96 | ok / gross |
| 212 | g5g4 / d8a5 | −145 / −150 | −77 | ok / ok (loss 68/73) |
| 251 | d8c8 / h7h5 | 0 / −532 | 0 | ok (= reference) / gross |
| 442 | d5e3 | −523 | −9 | gross (free best d5f6 −28) |
| 466 | e7d8 / f6e5 / h8h7 | 30 / −217 / −459 | 0 | ok (= reference) / gross / gross |
| 467 | c6d4 | −557 | −90 | gross (free best c6e5 −128, loss 38) |

Confirmed non-gross alternatives exist in 7/9 cases (169, 196, 209, 212, 251, 466; 49/442/467 only via the judge's own free move h7h5/d5f6/c6e5). ChatGPT's candidates from nonselective depth-3 are **gross in 49, 442, 467 and partly in 169/196/209** – the pure shallow ranking is not a reliable fix source.

## Why RC1 misses the good move (H512, RC1 exe, 25k → 2M nodes; `probe.out`)
- **251 – search miss.** Forced `d8c8` scores −68 at 25k while the free search picks e6b3 at −177; d8c8 appears at 100k nodes (−41) and is stable (2M: 0 cp). With `SEEPrune=0` the free 25k search finds d8c8 (−51). Evidence points to SEE pruning in the d8c8 subtree/refutations, not to root pruning (root is a PV node).
- **466 – ordering/selection.** Forced e7d8 −129 beats the chosen f6d4 −142 at 25k, yet the free search chooses f6d4; the reference becomes best only at 2M (−22).
- **169, 196, 209, 442, 467 – depth/evaluation.** The good move is scored *below* the chosen one even when forced (169 f3d4 191 vs 258; 196 d3c3 +23 at 25k, +172 at 500k; 442 d5f6 −231/−369 – RC1 itself disagrees with the judge up to 2M nodes). Needs depth or a better evaluation; not a search-rule defect.
- **49, 212 – noise:** ≤ 10 cp differences.
- Ablations at 25k (noLMR, noTTcut, RFPDepth 0, Futility 0, SEEPrune 0, noNMP): none changes more than 251 (SEEPrune 0) or 169 (RFP off).

## Isolated test of the only evidence-backed hypothesis
H512 + RC1 with `SEEPrune=0`, judged 504 dev gate (same tool/suite/judge): **25k 26/504 (RC1 24), rescued 4 / new 6, p = 0.75; 12 ms 23/504, rescued 5 / new 4, p = 1.0**; mean loss unchanged. **Refuted – not adopted.** Raw `dev-504-A0-seeprune0.json`.

## Conclusion
No isolated fix is justified by these nine cases: one is a search-selection effect (251), one an ordering effect (466), five are evaluation/depth limits, two are noise. The ≤ 8/504 goal is **not reached** (RC1: 24/504) and cannot be derived from this evidence; no strength claim is made. No source change was made.
