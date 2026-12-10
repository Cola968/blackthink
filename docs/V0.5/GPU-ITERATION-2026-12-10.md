# GPU iteration candidate (not measured)

Base b28a46ab7c3c706647add74fa168659e06781f07.
Current trainer already transfers entire uint8 BTDATA1 pack to CUDA once and
uses sparse-index embedding_bag. Replacing it with memmap+per-batch transfer
could make it slower. This patch introduces two independent opt-in arms:
--device-permutation moves the exact CPU-shuffled int64 permutation to device
once per epoch (extra 8*N bytes; at 25M rows <= 200 MB).
--fused-adamw asks PyTorch for native fused AdamW. No AMP or QAT changes.
Both flags are config-bound and require CUDA; legacy defaults are untouched.
Unsupported fused/deterministic kernels fail rather than silently fall back.

Syntax passed; PyTorch and RTX 4070 are unavailable here. Both torch tests
skip. No GPU measurements or numerical-equivalence claim.

Owner after N4: fresh identical short runs, same frozen pack/recipe/seed.
Baseline, permutation-only, fused-only; no two changes in first comparison.
Warm up; measure actual examples/s, peak VRAM, decode, embedding, optimizer,
checkpoint and validation costs. Verify batch order, resume, losses and
gradients; preserve quantization gates and independent same-time SPRT.
No production training reconfiguration or claims of 5-15x training speed.
