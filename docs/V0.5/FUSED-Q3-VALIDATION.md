# Q3 export validation de-duplication, 2026-12-10

Independent branch based on b28a46a. No change to active N4 acceptance,
training, exported network format, validation limits or score formula.
Opt-in `nnue_export.py --fused-q3` computes all four existing Q3
validation metrics in a shared pass. The original implementation
remains default and the oracle for verification.

At >= 1M validation rows, original fixed limits and batch=512:
2*100,000 + 2*1,000,000 = 2,200,000 decoded rows over four passes.
Shared pass decodes 1,000,160 rows (54.54% fewer decoded rows;
the 160-row partial error boundary is recomputed to preserve exact
batch shape). Integer NNUE calls cover 1,000,160 vs 1,200,000 rows;
plain float covers 1,000,160 vs 1,100,000; grid float unchanged at 100k.
All original per-metric reductions retain their original batch boundaries,
same samples and addition order. Same Q3 gates, same 1,000-position
engine cross-check, same output schema. These are exact derived work
counts, not timings. GPU/CPU torch wall-time gain is not measured.

Parity tests cover BT-A1/A2, factorization, pairwise and residual,
partial boundary and smaller validation sets, and require equality of
all four metric dictionaries. Syntax passed; tests skipped due missing
Torch in this sandbox. Do not enable until parity is confirmed on local
PyTorch; compare independent fresh export reports/net SHA and wall time.
No reduced validation sample, no shortened checks, no Elo claim.
