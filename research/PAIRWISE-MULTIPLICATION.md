# Pairwise cross-perspective output prototype

Status: scalar and AVX2 kernels plus parity test are **IMPLEMENTED, NOT RUN**. This branch is separate from the H768/H1024 branch and does not modify BTNN or production NNUE.

## Hypothesis and definition

For corresponding hidden channels after SCReLU clipping, compute
`q_i = floor(clamp(stm_i,0,255) * clamp(nstm_i,0,255) / 256)`.
The prototype implements only this quantized elementwise product. It represents a low-cost interaction between the two side perspectives without a full H×H outer product. Whether hidden channels learn useful cross-perspective alignment is an open training hypothesis.

A possible output head adds `sum_i(q_i * pair_weight[bucket,i])` to the existing output. This is not integrated. It would add H weights per output bucket (8H int16 parameters, 16H serialized bytes), plus H product operations and H multiply-accumulates per evaluation. It does not expand the feature transformer or accumulator. At H=512/768/1024/1536: +4,096/+6,144/+8,192/+12,288 parameters and +8/12/16/24 KiB payload. Product storage can be fused into the output kernel; a separate temporary costs 2H bytes.

The prototype uses exact floor division by 256. Maximum product is 65,025, which fits unsigned 16 bits; AVX2 `mullo_epi16` followed by logical shift yields the exact scalar result. Outputs are 0..254. The fixed parity test covers extreme int16 inputs, deterministic values, vector tails and H-sized lengths. Runtime parity is **NOT RUN**.

## Alternatives

- **Diagonal cross-perspective products (implemented primitive):** O(H) multiply/shift and O(H) output weights; least expressive, bounded cost.
- **Grouped low-rank products:** pair channels within small learned groups and project them; more expressive but adds projections and training/quantization complexity. Defer until diagonal pilot demonstrates signal.
- **Full outer product:** O(H²) activations/weights, unacceptable at H768–1536 for this CPU path absent strong evidence.

A network-level comparison needs trainer/Exporter support, QAT gradient checks, a new experimental format or explicitly versioned payload, scalar/SIMD parity, and equal-time chess tests. This branch does none of those.

## Commands after a lease

`cmake --build <build-dir> --target test_pairwise_multiply -j2`
`ctest --test-dir <build-dir> -R '^pairwise_multiply$' --output-on-failure --parallel 1`

No build, benchmark, training or match has run.
