# Verified N3 network handover

- Artifact: `artifacts/n3-verified/n3-best-verified.bnn`
- Size: 201,120 bytes
- SHA-256: `ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e`
- Architecture: H128, QAT-exported NNUE, WDL loss weight 0%.
- Training warm start: independently replicated N2; N2 network SHA-256 `9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22`.
- Best float checkpoint SHA-256: `096125881048cfaee087fb3ae7f3b3aa01fc5b5448557396575e0b2037ec75d5` (not included).
- Quantization report SHA-256: `f368975a3e012c70a96bd4b0f2f3ec5a8c3928140d55e48f51e810f1fa232459`.
- N3 data-generator engine snapshot cited in the local campaign report: `claude/n3-integration` commit `5e816efff5289b04fed8232fbd89d3be6aa19716`. This is the generator/source snapshot, not an asserted training-script commit.
- V11 integration target source snapshot: research-kit commit `8e018a5857f55a55cf0c56a70c66ef0f1ba6cfdf`; frozen V11 source provenance is documented as `c75c056f94544a8334d0f404c9c61b213e127593`, with all 24 `src/` file hashes recorded in `docs/V11-FROZEN-SOURCE/SHA256SUMS.txt`.
- Local source and copied artifact hashes were independently recalculated before commit and matched the expected SHA-256.

This handover contains only the N3 network and this metadata. It does not include training data, PGNs, credentials, or checkpoints. Recheck the file hash before using it. Loading into V11, V16 results, and any Elo measurements are separate validation steps and are not implied by this transfer.
