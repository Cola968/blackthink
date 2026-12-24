# Q3 measurement contract (quantisation gate), version 2

Written 2026-12-08, **before** any QAT net was measured on this branch. It replaces the single number "Q3 = float-vs-quantised error" of `N1-PLAN.md`, whose meaning silently changes once a net is
trained with quantisation-aware training (QAT): the "float" forward of a QAT net already runs on the export grids, so the old measurement only shows the final integer truncation
(`mean 0.4994 cp, max 0.9999 cp` in `INDEPENDENT-N1-REPORT.md` is exactly the signature of a uniform truncation error in [0, 1) cp), not whether quantisation damaged the net.
A pass of the old Q3 is therefore **not evidence of quantisation quality for a QAT net**.

## Three measurements, always all reported (`tools/nnue_export.py` report keys in brackets)
| id | what | forward used | applies to | gate |
|---|---|---|---|---|
| **Q3-FID** fidelity of the export | integer reference (contract arithmetic) vs the float forward **on the export grids** (`BTNet.forward(qat=True)`) on the whole validation split [`fidelity_export_grid`] | export grids | every net, QAT or not | max abs error ≤ 1.1 cp (final truncation < 1 cp + float32 noise); any larger value is an implementation bug (rounding mismatch, clamp, feature order), never a tuning matter |
| **Q3-PTQ** post-training quantisation error | integer reference vs the **plain** float forward of the same weights [`float_vs_quantised_validation`] | plain | the original gate; binding only for nets that were *not* trained with QAT | mean ≤ 5 cp and max ≤ 60 cp (unchanged) |
| **Q3-DMG** damage to accuracy | validation MSE against the score target (`sigmoid(cp/400)` vs `sigmoid(score/400)`, the selection metric of `N1-PLAN.md` amendment 3) of the **integer** network [`integer_val_score_mse`] relative to the best **plain-float, non-QAT** run on the same pack and recipe family [`--float-reference-mse`] | integer | every net | `integer_val_score_mse ≤ 1.05 × float_reference_mse` (a QAT net that is *better* than the float reference passes; the reference run is named in the report) |

Rules
1. Q3-FID and Q3-DMG are required for any net that is exported; Q3-PTQ is required only for a net without QAT, and is reported (not gated) for a QAT net.
   A QAT net may therefore not be called "Q3 passed" on the strength of Q3-FID alone.
2. All three are computed on the frozen validation split of the pack the run was trained on (the exporter refuses a different pack). No threshold is adjusted after a measurement.
3. For QAT, checkpoint selection (`--save-best`, lowest `val_loss`) uses the validation split; this is model selection, so Q3 on the same split is optimistic by a small, unmeasured amount. The strength test
   (SPRT with fresh openings) is the independent check; nothing is adopted on Q3 alone.
4. Float32 training arithmetic: QAT computes the grid decision in float64 exactly like the exporter (`numpy.rint(float64(w) * scale)`, ties to even), so the exported integers are the integers the forward used.

## Review notes on the independent QAT implementation (Codex, `7fa4b14`)
- Fake-quantisation of `ft.weight`, `b0`, `w1`, `b1` on QA / QA / QB / QA²·QB grids with a straight-through estimator matches `nnue_export.quantise`: confirmed by reading both and by the tests below.
- Original rounding was done in float32 (`torch.round(x * scale)`), the exporter rounds in float64: they can disagree on near-ties (one weight off by one grid step). Fixed here (float64 decision); the effect is tiny but made the two paths not provably identical.
- The original test used a freshly initialised net (weights ≈ 0.08, activations far from the clamp), which cannot show clamp or saturation errors; `test_qat_fidelity_saturated_net` uses large weights so many hidden units sit at 0 and at QA.
- No range enforcement during QAT: the exporter's overflow bounds (`|b0q| + 40·max|W0q| ≤ 32767`, `|W1q| ≤ 128`) are only checked at export; training relies on `CLIP`. A net that violates them is rejected at export (never loaded by the engine).
- The selected checkpoint "step 1332" of `INDEPENDENT-N1-REPORT.md` is not the trainer's final checkpoint and the selection code is not in the repository; `--save-best` (added here) makes this reproducible.
