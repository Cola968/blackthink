# BT endgame: exact draw-only KPK, research only

Pinned source 39f631be163c849088ffe4aa9b77fdf59b7fd0fe, Gen13-c0 SHA256 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96. Existing independent own KPK retrograde solver SHA256 248e38472a0e8e5d9904ba7852ba6fa82afa660a1bab93492e1b0e0b7f2ccd76. Theoretical draw bitset 49,152 bytes SHA256 d0c57267ea36a0c75053be1769dd2ce0bbfcc6f2ed84072cfd4ead9c5ae77975. No foreign labels or weights. No training gate authorization.

## Design
Unlimited-move KPK draws remain draws under repetition/50-move rules. No theoretical win or mate estimate is substituted. Interior negamax/qsearch only; root always chooses moves; excluded-move verification is not cut off; qsearch preserves terminal precedence; reject non-KPK, EP/castling. Guard macro default off. Terminal and 50-rule positions checked by regression; unsupported win and EP positions fall through. Real 50-move DTM not claimed.

## Build and verification
Linux x64 AVX2/BMI2, GCC C++20 -O3 -DNDEBUG, 1 thread, same UCI settings as prior MAX-A2/Gen13 reference. OFF search object and linked binary exact byte equality against A018 rebuild. OFF SHA256 243aa5fefe1e429622816de71fddbdca35cf759da7cb0a6cd3a7011f11f0b786; ON b7a903ce86ee5e1d7deff91f053650b4ece1638ac8c7239de95d951489f1c232. Four existing regression suites passed (perft, N6 correctness, TT halfmove, search) plus exhaustive adapter test 662,704 valid color-normalized cases: 217,576 draw, 445,128 win rejected. Halfmove99, guard EP and castling tested on all valid cases.

64 prior synthetic technical fixture probe (32 draw,32 win; balanced pawn-side to move) at 5000 nodes: draw abs CP>=100 8→0; exact draw0 24→32; no WDL-losing moves in either arm. Median draw completed depth 16→127; actual aggregate nodes 248,392→192,751 due to early exact return, not speed measurement. These are technical diagnostics, not strength/holdout evidence.

32 distinct synthetic KPKP opening-position pairs with color swap, 5000-node budget, 64 games, no cap. WDL 16/32/16, penta [0,1,30,1,0]; 6,132,435 actual nodes, 2,046 plies. Approximate pair-level CI is roughly ±15.3 Elo at 95%; cannot infer general Elo from targeted artificial positions. No independent time test performed (shared host, no exclusive timing). No adoption: retain neutral candidate for potential future endgame combination only if justified independently, do not claim improvement in overall play.

Reproduce from isolated saved directory via BUILD.sh, compile test_kpk_draw.cpp without NDEBUG against position.o, run probe.py and screen.py with python-chess. Their outputs are development fixtures only. Use existing Gen13-c0 reference network (not duplicated in ZIP). Raw PGN, JSONL, build logs, test logs kept privately.
