# N6 experimental wide BT-A2 scaling (not a release)
Base: 6cef61cb7f6fa94b51f158c2a06d881f55a40ea5. The existing A0/H256 and
B0/H512 campaign is unchanged. This branch is optional, with no default hidden
width change. BTNN format, eight king buckets and eight output buckets unchanged.

The loader, binary/checkpoint widener, exporter and trainer agree on 16..1024
in multiples of 16. For H1024 the AVX2 dense per-perspective lane bound is
2*255^2*128*(1024/16) = 1,065,369,600; each half has its own int32 accumulator
and the reduction/combined score uses int64. The wide integer exporter chunks
the gather according to the actual decoded feature count (max gather 128 MiB),
not the total validation size; outputs and order are unchanged.

## Isolated Linux verification (2026-12-13)
- GCC C++20 AVX2 build successful.
- Format/kernel targeted suite: PASS, 4,800 randomized scalar/AVX2 pairs,
  H1024 saturation and opposing maximal halves (exact 800 cp), updates/refresh.
- H256 -> H384/H512/H768/H1024: each 1,019 FENs, 33,521 exact scalar,
  SIMD and incremental/refresh checks including castles, EP, promotions.
  All used a synthetic untrained BT-A2 net. Total 134,084 checks.
- Deterministic binary widening/invalid width rejection PASS.
- Python syntax PASS; Torch checkpoint/QAT and integer gather chunk tests
  written but skipped here (Torch unavailable). Required on training host.
- Full NNUE suite was interrupted after the UCI evaluator-switch portion
  took longer than the allotted smoke window; do not claim a full suite PASS.
- Preliminary two-pass bench 8, one thread, same synthetic net widened with
  zero new output weights: exactly 5,313,154 nodes at every width. NPS range
  (M/s): H256 1.623–1.628, H384 1.471–1.595, H512 1.484–1.498,
  H768 1.371–1.466, H1024 1.122–1.195. Some runs overlapped local build/test
  activity; this is directional only, not a controlled Ryzen benchmark or
  evidence of strength. Re-measure on the production CPU with a trained net.

## Candidate ladder after A0/B0
1. Freeze same teacher, groups/split, dataset, QAT recipe, update budget and
   checkpoint selection; no N3-4k in the pure-N6 experiment.
2. Finish A0/H256 and B0/H512 first. Measure equal time and equal nodes;
   compare overall/new/old blunders and an untouched holdout. Require Q3,
   incremental parity, and a time-SPRT. No claim that wider means stronger.
3. At 10–25M labels compare H512 and H768 on identical data. H384 is an
   inexpensive alternative if H512 does not win. Only promote H1024 if the
   wider net earns its CPU cost; do not train all widths simultaneously.
4. BT-A3 (new king buckets / feature layout) is a separate architecture
   experiment requiring independent engine/export/train/data parity.
   SPSA and PGO follow the selected architecture. External calibration follows
   the final candidate. Do not disturb live SPRTs or release/deploy without approval.

Parameter count without padding: (6144 + 1 + 16)*H + 8;
BTNN payload plus header: (2*6144 + 34)*H + 160 bytes.
