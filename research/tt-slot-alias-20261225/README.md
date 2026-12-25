# TT slot-base alias, research only

Pinned base MAX-A2 39f631be163c849088ffe4aa9b77fdf59b7fd0fe. Original Gen13 network SHA256 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96. Existing independent profile found TT probe 29.76% sampled self time (54M fixed visited nodes); existing TT prefetch already investigated, do not repeat it.

Actual disassembly shows compiler already unpacks TTEntry via 2 64-bit stores. Baseline probe needs dependent Storage pointer -> vector begin load before slot data/kx. Candidate stores a raw non-owning alias to vector base beside mask, while shared_ptr remains sole lifetime owner. One Storage allocation and vector construction per resize; no subsequent vector mutation. New resize creates replacement before assigning owner and alias. Copy/share retain both the same owner and pointer; explicit move clears old alias, self move guarded. No changes to slot layout, 16B packing, table size, hash, score, generation, replacement, halfmove buckets, atomic memory ordering or read/write sequence. Rebuilt all affected TUs due class layout change, not linked to old object layout. Candidate actual optimized assembly directly adds cached Slot* to indexed offset; removes dependency.

Rebuild private branch root:
```bash
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc \
  src/{position,movegen,eval,search,see,tt,uci,sha256,evaluator,nnue,main}.cpp -o blackthink
for t in test_perft test_search test_uci test_n6_correctness test_nnue_kb test_nnue_mirror test_tt_halfmove; do
  g++ -std=c++20 -O2 -mavx2 -mbmi2 -pthread -Isrc -Itests tests/$t.cpp \
    src/{position,movegen,eval,search,see,tt,uci,sha256,evaluator,nnue}.cpp -o "$t"
  timeout 60 "./$t"
done
```
The raw receipts show 7/7 full suites, 96/96 actual searches fixed nodes (72 100k and 24 5k diagnostic accumulator verify), plus explicit copy/move/resize/share/self-move/clear ownership test and 1.2M colliding slot atomic two-thread smoke with zero wrong accepted hits (not formal race proof, same exact atomics as baseline). Actual UCI two-thread 5k-node smoke twice, Hash resized 64->32, legal bestmoves and exit0.
No speed or Elo claim until measured. No training or net changes. Research only; no main/Champion modification.
