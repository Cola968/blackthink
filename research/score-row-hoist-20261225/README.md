# ScoreMoves continuation-row hoist (research only)

Base: MAX-A2 commit 39f631be163c849088ffe4aa9b77fdf59b7fd0fe. Gen13 c0 expected SHA256 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96. AVX2/BMI2, no AVX512, no NNUE changes.
Only src/search.cpp: compute continuation-history bases once at first quiet move needing score, reuse row offsets. Missing prior moves use a static zero-valued row, keeping score exact. Cont4 optional; disabled continuation skips code. No search policy, order, thresholds, or defaults changed.

In private branch root, build:
```bash
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc \
  src/{position,movegen,eval,search,see,tt,uci,sha256,evaluator,nnue,main}.cpp -o blackthink
for t in test_perft test_search test_uci test_n6_correctness test_nnue_kb test_nnue_mirror test_tt_halfmove; do
  g++ -std=c++20 -O2 -mavx2 -mbmi2 -pthread -Isrc -Itests tests/$t.cpp \
    src/{position,movegen,eval,search,see,tt,uci,sha256,evaluator,nnue}.cpp -o "$t"
  timeout 60 "./$t"
done
```
For UCI run with exact Gen13 net; set Threads=1, Hash=64, EvalMode=nnue, PawnHist=1, ContHist=1, CaptHist=1, BadCaptOrder=2, IIR=1, TTEval=2, Razor=1, LmrAdapt=1, LmrHist=1, HistPrune=1, FutLmr=1, Singular=1, NodeTM=0.
Local scripts use the retained base archive and frozen technical FEN cohort (not sealed holdout). Benchmark prerequisites: exclusive machine reservation and exact fixed-node parity; before measurement no speed/Elo claim. Testing includes 96 default cases (72 100k and 24 5k diagnostic accumulator verify) and 24 each Cont4=1, ContHist=0, 20k budget. Actual tests 144/144, 7/7 regression suites.

Profiling: GNU gprof, -O3 -pg, direct main-thread search driver using same MAX-A2 and Gen13, 18 FENs (6 opening, middle, end) × 3M = 54M visited; the GNU sampled self-time shares are approximate and instrumentation perturbs performance. TT probe 29.76%, negamax self 17.36%, score_moves 8.23%, LegalFilter 6.60%, update_avx2 5.36%, evaluate_avx2 4.17%, SEE 3.77%, legal_after 2.97%; TT prefetch already studied independently by Claude, so this patch targets score_moves alone. No perf event access used (perf unavailable). No training changes or files.
