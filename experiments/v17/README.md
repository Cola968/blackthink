# V17: isolated time management, move execution and capture reductions

Experimental only. No main / bot changes, no external labels or networks.
Base is V16search (kit `8e018a5857f55a55cf0c56a70c66ef0f1ba6cfdf`, which pins V11 and its patch stack). Build each patch independently; default options are unchanged. N3 was fetched from private `codex/n3-network-handover` commit `c58add2955455d9f86adb1f4ad4f55d69c7adde5` and locally verified as SHA-256 ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e (201120 bytes). V16search UCI loaded it successfully, hidden 128, readyok. N2 and N3 results are separate; neither is an absolute calibration. N3 time candidates use BadCapLMR=0 in both arms (not yet confirmed on N3).

- move.patch: relocate nonpromotion piece through fused bitboard XOR, incremental hash only in make; preserve unmake saved hash. 29,703 positions and 920,147 legal make/unmake transitions verified including promotions, castling and en passant, hashes recomputed. Bench medians +0.25% depth 9 and +2.35% depth 10, identical fixed-depth search. Not a strength claim.
- time.patch: SoftUse default 50, candidate 75/100; TimeMoves default 30, candidate 24. Preserve explicit movestogo and movetime; change only game clock iteration/soft allocation.
- search.patch: BadCapLMR level 2 permits an additional ply reduction for deeper later bad captures; BadCapMargin 12 re-searches some near-alpha outcomes, default 0. No confirmed improvement.
- New opening seed 2026121701, 1588 unique positions after excluding the original 5200 FENs by first four FEN fields, SHA-256 1963c561683b9d6562d0791d652b912d8f5640943544aa8cf4dbbec5cc99770c.
- Same binary A/B, one thread and 16 MB hash, pins workers to distinct available CPUs (Linux), no score adjudication, 260 ply cap, paired colors. Treat incomplete games as missing and report both counts. Bootstrap CI on complete pairs is exploratory. These are screening samples, not acceptance SPRTs.

## Reproduce (Linux)
Use the kit in a fresh worktree, prepare v16search, copy the files from this folder to the kit's experiment root (the directory with v16search, referee, openings_v11.fen and build_v14.sh).
```bash
for x in move time search; do cp -r v16search v17$x; (cd v17$x && git apply ../patches/$x.patch); bash build_v14.sh v17$x; done
g++ -O3 -std=c++17 -I v16search/src openings_v17.cpp v16search/src/{position,movegen}.cpp -o openings_v17
./openings_v17 > openings_v17_raw.fen
python filter_openings_v17.py openings_v11.fen openings_v17_raw.fen openings_v17.fen
echo '1963c561683b9d6562d0791d652b912d8f5640943544aa8cf4dbbec5cc99770c  openings_v17.fen' | sha256sum -c
V17_BINARY=v17time/blackthink V17_EXTRA='{"soft75":{"BadCapLMR":1,"SoftUse":75},"soft100":{"BadCapLMR":1,"SoftUse":100},"moves24":{"BadCapLMR":1,"TimeMoves":24}}' python match_v17.py time-screen clock 3000 0 24 soft75 soft100 moves24
V17_BINARY=v17search/blackthink V17_EXTRA='{"bad2":{"BadCapLMR":2},"margin12":{"BadCapLMR":1,"BadCapMargin":12}}' python match_v17.py cap-screen nodes 12000 120 24 bad2 margin12
export BT_NET=/absolute/path/to/n3-best-verified.bnn
export BT_NET_SHA256=ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e
V17_BINARY=v17time/blackthink V17_EXTRA='{"base":{"BadCapLMR":0},"soft75":{"BadCapLMR":0,"SoftUse":75},"moves24":{"BadCapLMR":0,"TimeMoves":24}}' python match_v17.py n3-time-screen clock 3000 240 24 soft75 moves24
python summarize_v17.py
```
For a later confirmation use distinct openings, `BT_INCREMENT_MS=100` and clock 10000. Never claim EAS from style-proxy counts. No candidate accepted without confirmation.
