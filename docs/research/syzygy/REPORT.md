# Optional root-only Syzygy adapter (V11 + N3)
Base: c75c056f94544a8334d0f404c9c61b213e127593. No geometry, rule50 evaluation damping, adaptive-time or N4 changes. No change to selfplay/search tree.
Build with CMake -DBT_FATHOM_DIR=<directory containing tbprobe.c and tbprobe.h>. Default build needs no Fathom. External dependency tested: MIT-licensed Fathom as vendored in MichaeltheCoder7/Supernova commit e2de2259c717c7611b5f0db1aaef224257a8d3c6, src/Fathom; retain upstream license. Not vendored into this repository; no external evaluation weights. Linux GCC release build C++20 -O3 -march=native -pthread, Fathom C -O2. Windows build remains to be verified.
Set UCI SyzygyPath to a local table directory; default <empty>. Root only, at ≤5 pieces, no castling, no ponder/infinite/mate/searchmoves. Probes legal moves with exact DTZ/WDL including actual halfmove count. Missing path/files or inconsistent result falls back to baseline. A tablebase hit emits tbhits 1. No network use at runtime. The external source is global-state serialized by mutex. Use only locally verified table files. 3/4-piece actual fixtures tested; full five-piece coverage not tested.
N3 network SHA256 ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e.
Results against independent DTZ defense: 12/12 original KQKN wins, 1/1 historical Supernova position, 24/24 independent KQKN wins, 8/8 KQK wins and 12/12 theoretical draws preserved. 57 games total, no illegal moves. Raw results.json and games.pgn.
Disabled parity: fixed-depth-5 score, nodes, PV and depth equal for 13/13 FENs independently in each state (empty, nonexistent path, enabled then disabled), 39/39 total. Classical bench 55472; N3 bench 56914 with identical per-position nodes, best move and score.
Only an endgame functional gate; no full-game Elo estimate or Windows deployment. Keep Syzygy disabled for N3/N4 relative benchmarks.

Additional tests: missing five-piece table and castling-right position both match baseline score/nodes/PV/depth; restricted UCI searchmoves is obeyed. Reproduce using `python tools/test_syzygy_root.py --engine <candidate> --baseline <v11> --net <N3.bnn> --tables <table-dir> --fixtures docs/research/syzygy/results.json`.

Input SHA256:
```
9d3518b12df3d2006441df758bce31e961346e70a11920aaad75c647003bb6e7  tb/KNvK.rtbw
0e49a0f2810a131c32fc14872e83044aa9810ce2c86df071851512077291fc25  tb/KNvK.rtbz
517667dff787162dbb1ed9d5d6484d30ee854e686ee0675c08d99ecf045d2d50  tb/KQvK.rtbw
71ea9444fa5bd42897d781a0c356975ea6f23e0f65a4254e470897031c161c8c  tb/KQvK.rtbz
ba07bd47c6eaa20904b595f43e171c6fc70fcc056cb33696fe12ed254c546100  tb/KQvKN.rtbw
0e99385bbd903975f8511751379079aa3b6663dd093f43b9ac951a97bd938371  tb/KQvKN.rtbz
e65f2f605763ecbec6463606e7493f914e016e4423a5d53634b21eabf973a88e  refs/supernova/src/Fathom/LICENSE
a65cf56db5b6262c7710c5ca6a247417436e2752ae43d48b4cd23218eb921c82  refs/supernova/src/Fathom/stdendian.h
119f19fa8714686798ca7be011e5b234f99c93aec751e9492f2664757d6c029d  refs/supernova/src/Fathom/tbchess.c
295efa020ccb07805c5c5913cf100437cc06b7b53a92cd756d349cc6aa43780c  refs/supernova/src/Fathom/tbconfig.h
a9831b9b40332384a346ccbb5c94f943fd69aa44493e5ae5e805a77383ffdc45  refs/supernova/src/Fathom/tbprobe.c
2ae7d1cc4378ae5236961ba9e22d23871bf886e3a9d5077462b8dacb21c8503c  refs/supernova/src/Fathom/tbprobe.h
```
