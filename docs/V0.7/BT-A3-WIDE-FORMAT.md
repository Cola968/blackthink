# Experimental BT-A3 wide network format

Status: research candidate only. This document does not modify the binding v1/v2 contracts. H512 v2 files remain unchanged and continue to use file version 2 / arch_id 2 / feature_set 3. Wider A3 files require the new identifiers below.

## Version 3

- Magic: `BTNN`
- File version: 3
- Architecture ID: 3 (wide BT-A3)
- Feature set: 3 (existing horizontal king mirroring)
- Feature count: 6,144
- Hidden width: a multiple of 16, from 528 through 1,024
- Output buckets: 8
- Activation and quantisation: unchanged SCReLU, QA=255, QB=64, SCALE=400
- Header: same 128-byte structure; payload formula remains `(2 * 6144 + 34) * H + 32`
- Payload order and checksum rule: identical to BTNN v2
- Output-bucket scheme: header flags 0 or 1, as in v2

The C++ runtime maps v3 to the existing internal king-bucket evaluator while preserving the explicit file version and architecture ID. It rejects v1/v2 files above H512 and rejects v3 unless it is feature set 3 and H>512. This keeps old format semantics explicit.

## Function-preserving H512 expansion

`tools/nnue_expand.py` accepts an H512 v2/A3 parent and creates a v3 wide candidate. For each feature row, it copies the first 512 quantised values and writes zeros into neurons 512..H-1. It copies the 512 accumulator biases and zeroes the extension. For every output bucket, it copies the original side-to-move output weights to [0..511], copies the original non-side-to-move weights to [H..H+511], and zeroes all added output weights. Output biases, bucket scheme, and provenance are copied.

Thus every pre-training accumulator and final integer score is mathematically unchanged. `tests/test_nnue_expand.py` checks this on deterministic feature lists; the test has **not been run** here. Runtime loading, C++ scalar/AVX2 parity, incremental updates, quantisation, and actual H768 trained-network behavior remain unverified.

## Bounds and resource estimates

The accumulator safety condition remains the existing loader check per hidden unit. At H=1,024, an AVX2 int32 lane can receive at most 128 pair-sums; each pair is bounded by 16,646,400, so the conservative lane bound is 2,130,739,200 (< 2^31, with a narrow margin). The existing H1024 max-magnitude regression is intended to exercise this bound; it is **NOT RUN**.

| H | Expected full A3 file size | Per-evaluator accumulator stack | Finny accumulator data |
|---:|---:|---:|---:|
| 512 | 6,309,024 B | 512 KiB | 32 KiB |
| 640 | 7,886,240 B | 640 KiB | 40 KiB |
| 768 | 9,463,456 B | 768 KiB | 48 KiB |
| 1024 | 12,617,888 B | 1 MiB | 64 KiB |

Values include the 128-byte file header and are calculated from the payload formula. They are not measured RSS, latency, or throughput.

## Trainer/export preparation

The research branch now adds `--arch 3` A3-mirror encoding to the generic trainer, an H512-to-wide checkpoint initializer (`--widen-init`), and exporter/reader support for v3/arch3. The checkpoint initializer copies the H512 function, gives new hidden units a positive bias with zero feature weights and zero output weights, so initial output scores are unchanged while added output weights can receive gradients. Once those output weights move, gradients can flow into the new feature rows and biases. A prepared test checks quantized score equality and both stages of gradient flow; it is **NOT RUN**.

The standalone `tools/nnue_expand.py` remains useful for neutral expansion of an already quantized file; it zero-pads every new channel and cannot itself create trainable gradients. The code path is not yet validated. Claude must compare it with the active Gen16 pipeline, confirm data/teacher compatibility and review the training configuration before starting any pilot. No training was run or requested by this branch.
