# N6 datagen speed plan (Ryzen 7 5700X) — prepared, NOT yet measured

Branch `claude/n6-datagen-speed` (from `chatgpt/n6-teacher-automation` c3659d6). Teacher, nodes (40k), profile, search params and seeds are never changed. No benchmark has been run on this branch; no speed-up is claimed.

**Baseline (measured in production run):** 16 workers, hash 16 MB, spike-narrow/deep 5 %: 750-763 raw train rows/s (calibration: 8 w 462, 12 w 587, 16 w 623 rows/s on a short run). Unique share after dedup in the 25M pack: 96.1 % (25.1M / 26.07M raw), i.e. about 735 unique rows/s. Goal: 1,000 raw rows/s first, 1,500 later, without quality loss.

## Levers (each measured separately, same net/seed/params)
1. Workers (12/16 on 8C/16T) and TT hash (16/32/64 MB; changes search, so it is a quality screen, not just speed).
2. PGO build: Codex' `tools/n6_pgo_build.py` (branch `chatgpt/n6-throughput`) is GCC/znver3; our production selfplay is llvm-mingw clang (`-O3 -march=znver3 -flto`). A PGO build must use the same compiler for baseline and profile; profile only on own non-holdout positions, verify on disjoint ones.
3. Lazy NNUE accumulator / shared network between threads: a native multi-threaded selfplay (shared weights, one process) is NOT implemented here; Codex' shared-network work is for labeling (`label-parallel`), not selfplay. Needs a separate design + exact-equality test against the process-per-worker output.

## Benchmark tool
`tools/n6_datagen_bench.py`: fresh root per configuration, identical seed/profile/params, alternating order over repeats, fail-closed idle check, `--exclusive-cpu-confirmed`, output `summary.json` with raw rows/s, **unique rows/s**, duplicate share, |cp| percentiles and WDL shares (quality screen), engine/net sha256.

```
python tools/n6_datagen_bench.py --net C_R2-calibrated.bnn --out bench --engine base=bt_selfplay.exe --engine pgo=bt_selfplay_pgo.exe \
  --workers 12 16 --hash 16 32 --raw-rows 150000 --repeats 2 --exclusive-cpu-confirmed \
  --teacher-param TM07=1 --teacher-param ThreatOrdering=1 --teacher-param ThreatLMR=1 --teacher-param CorrHist=0 --teacher-param GuardKingPressure=0 --teacher-param IIR=0 --teacher-param Singular=0
```
Run only in an exclusive CPU slot (no Codex SPRT/match). A candidate build is accepted only if score/WDL statistics stay within noise of the baseline and a 512-game replay passes. Unique-row throughput of a 25M+ campaign must be measured with the real dedup pack, not from the short sample.
