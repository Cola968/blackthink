# Big NNUE preparation (H768 / H1024), 2026-12-19

Status: technical preparation only. No strength claim; random-weight nets prove nothing about Elo. Nothing here was trained or played.

## 1. Findings: where does 512 live?

The hidden size is NOT a compile-time constant of the kernels. It is read from the .bnn header (offset 20, u32) into `Network::hidden` (src/nnue.cpp:106-110 area, `load_memory`), and all buffers are sized from it at run time:
- Feature-transformer, bias and output arrays: `aligned_array(NF*H)`, `(H)`, `(8*2*H)` in load_memory (src/nnue.cpp, after "auto net = make_shared<Network>"); payload size `(2*NF+34)*H+32` (src/nnue.hpp `payload_bytes`), checked against header field 48 and the file size.
- Accumulator stack and Finny cache: src/evaluator.cpp:20-22 (`STACK_SIZE*2*hidden_`, `2*FINNY_SLOTS*hidden_`); copy/refresh use `hidden_` (evaluator.cpp:34-54, 132, 151). No stack arrays of size 512 anywhere in src (grep of `512`: only an unrelated char buf in selfplay_main.cpp:197).
- Kernels (scalar and AVX2) loop on `H` with step 16 int16 lanes (refresh_avx2, update_fixed, add_rows_avx2, dense_half_avx2). Requirement: H % 16 == 0 (enforced by HIDDEN_STEP). No register blocking by 512, no unrolling by a fixed H. All loads/stores are unaligned (`loadu`/`storeu`); the 64-byte aligned allocation is a bonus, not a requirement.
- The only 512 limits were: `MAX_HIDDEN = 512` (src/nnue.hpp, used by the loader range check and `MAX_FILE_BYTES`), the test case "hidden 528" in tests/test_nnue.cpp:115, and the Python exporter/validator range (tools/nnue_export.py:46-47, 100). Header has no hash tied to H besides the SHA-256 over header fields + payload (file_checksum), which covers any H automatically.

Quantisation and overflow vs. H:
- int16 accumulator bound is per hidden unit: `|b| + 40*max|w| <= 32767` (ACC_BOUND_TERMS=40, load_memory); independent of H.
- Output layer: `t = c*w` fits int16 (|c|<=255, |w|<=128, 32640); `madd(t, c)` gives pair sums <= 2*255*32640 = 16.6M per iteration into int32 lanes; each lane gets H/16 additions per half. Lane bound H=512: 32 it -> 5.3e8; H=768: 48 -> 8.0e8; H=1024: 64 -> 1.07e9 (< 2.147e9 OK). Per-lane int32 would overflow at about H=2048 for worst-case weights, so MAX_HIDDEN must not exceed 1024 without changing the accumulation (final reduction is already int64). This is the one real, H-dependent limit; documented here and at the constant.
- Final `T*400/(255*255*64)` is int64: no issue.

## 2. Memory / cache per size (arch BT-A2, 6144 inputs; ESTIMATES unless marked measured)

| | H512 | H768 | H1024 |
|---|---|---|---|
| FT weights (6144*H*2 B) | 6.3 MB | 9.4 MB | 12.6 MB |
| .bnn file | 12.6 MB | 18.9 MB | 25.2 MB |
| acc per ply (2 persp * H * 2 B) | 2 KB | 3 KB | 4 KB |
| stack (256 plies) | 0.5 MB | 0.75 MB | 1 MB |
| Finny cache (2*16*H*2 B) | 32 KB | 48 KB | 64 KB |
| output layer (8*2H*2 B) | 16 KB | 24 KB | 32 KB |
| row touched per feature | 1 KB | 1.5 KB | 2 KB |

Ryzen 7 5700X (32 KB L1d, 512 KB L2/core, 32 MB L3): FT never fits L1/L2 at any size, but fits L3 (even with several threads sharing it, 12.6 MB < 32 MB); hot rows (kings/pawns, recently used buckets) live in L2. Per node only 3-4 rows (sub/add) are read: ~4/6/8 KB of FT + 2/3/4 KB parent accumulator. The Finny cache (32/48/64 KB) alone already exceeds L1d at H1024, and with the stack top plus output layer H1024 starts evicting search data from L1. Expected: eval cost scales roughly linearly with H (all passes are streaming, 16 lanes per op), cache misses scale with row bytes.
NPS ESTIMATE (not measured, assuming NNUE ~40-50 % of node time): H768 about -15 to -20 %, H1024 about -25 to -35 % versus H512. Micro measurement below supports linear-ish scaling of kernel cost.

Measured micro-benchmark (SPEED ONLY, random weights, 1 thread, machine busy with other jobs so noisy, +-30 %): tests/n6_big_hidden.cpp bench, BT-A1 random nets for H768/H1024, real A2 H512 net as baseline:
- incremental update(x2 perspectives)+evaluate per node: H512 about 149-151 ns, H768 154-187 ns, H1024 227-259 ns.
- ev.reset (full refresh, both perspectives, ~30 pieces) + evaluate, 1000 positions: H512 0.75-1.22 us, H768 1.16-2.12 us, H1024 1.34-2.57 us (very noisy).
Treat as: H768 about 1.0-1.25x, H1024 about 1.5-1.7x the H512 eval-kernel cost per node.

## 3. Trainer cost (tools/nnue_train.py; reading only, no GPU used)

Model `BTNet` (nnue_train.py:168-185): `EmbeddingBag(nf+1, H)` float32, `b0[H]`, `w1[8, 2H]`, `b1[8]`; default batch 16384 (`--batch`), AdamW-style optimiser, `--hidden` free (default 128), exporter accepts H%16==0.
- Parameters (A2): H512 3.15 M + 8.2 K; H768 4.72 M + 12 K; H1024 6.29 M + 16 K. With Adam (weights, grad, 2 moments, fp32): 50 / 76 / 101 MB. Negligible against 12 GB.
- Activations: B*2*H fp32 per tensor: H512 67 MB, H768 100 MB, H1024 134 MB; with SCReLU/backward a handful of tensors: roughly 0.4 / 0.6 / 0.8 GB (ESTIMATE). The dense `EmbeddingBag` gradient is the large item: dense grad of the full table is already counted above. 12 GB is not a constraint at batch 16384, even at H1024.
- Step time (ESTIMATE): gather/scatter of 2*~30 rows*H per sample and the output matmul are both linear in H, so H768 about 1.4-1.5x and H1024 about 1.8-2x the H512 step time; the optimiser step on the dense table is also linear in H.

## 4. What changed in the code

- src/nnue.hpp: `MAX_HIDDEN` 512 -> 1024 (loader accepts any multiple of 16 in 16..1024; H512 path untouched).
- tests/test_nnue.cpp:115: negative header case moved to 1040 (> 1024), since 528 is now valid.
- tools/nnue_export.py: size validation range 16..1024.
- tests/n6_big_hidden.cpp (new): `evalfens` (24 FEN scores, SIMD vs scalar), `mknet H out [seed]` (RANDOM-weight A1 net writer, self-checks loading), `bench` (1000-position eval micro-benchmark). Random nets for smoke tests go to the untracked scratch/ folder.

## 5. Bit-identity test (H512 champion h512-a10w.bnn, BT-A2, 6144 inputs)

Binary built from the unmodified src (before) vs. after the MAX_HIDDEN change; `evalfens` on 24 FENs: output files byte-identical (cmp), and SIMD score == scalar score for all 24. Reproduce: build tests/n6_big_hidden.cpp with all src/*.cpp except main/perft_main/selfplay_main, run `evalfens <net>`, diff against the output of a build of the parent commit.

## 6. Recommendation (data vs. capacity)

H768 is technically affordable (engine, trainer, memory, about 15-20 % NPS cost in the estimate). Data is the limit: one generation is about 11 M rows; A2 H768 has 4.7 M trainable FT parameters (H512: 3.15 M), i.e. 2.3 rows per parameter versus 3.5, and the 8 king buckets each see only a slice of the rows (about 1.4 M per bucket slot on average, far fewer for rare buckets). Recommend: do not move to H768 on a single 11 M generation; consider it only with pooled data of at least about 30 M rows (2-3 generations, de-duplicated) and judge it by validation loss on the held-out set first, then by a normal SPRT that must also overcome the NPS cost. H1024 is not recommended at this data size. Any such claim requires measurement; none was made here.
