Based on the existing own BT-A3 design e50179c, not foreign weights.
A3 adds 276 pawn-structure features to the 6144 A2 features. Deferred
accumulators store pawn bitboards per dirty frame, apply feature-set deltas
on demand and refresh actual positions on king-bucket crossings. Finny
cache holds PSQ only. Null, EP, capture, castling, promotion and unwind are
tested with both scalar and SIMD. H32/H256/H512, both activations and output
bucket schemes passed randomized incremental/full-refresh and scalar/AVX2
comparison. Synthetic A3 nets are test fixtures and not trained models.
The existing v2 header architecture and feature IDs, dimensional and file
checksum checks remain unchanged; old A2-only engines reject arch 3.
Export reports also record a feature schema fingerprint (sidecar, not an
incompatible header change). Verify exact arch/width before deployment:
python tools/n5_network_manifest.py model.bnn --arch 3 --hidden 512
Training ports optional epoch permutation cache, device permutation,
fused AdamW and Huber from #28; validation remains MSE. All CUDA features
require the owner-approved GPU option. No actual CUDA run here. Verify
CPU/GPU feature decoding, resume and export Q3 on RTX 4070 before use.
A2 H256 -> A3 H256 is a separate ablation; H512 is a separate width trial.
Existing warm starts reject width mismatch; no silent padding or copied
foreign scores. Train H512 fresh unless a validated width migration is added.
Threat-input redesign is separate; A3 pawn features are not threat features.
