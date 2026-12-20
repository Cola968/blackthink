# GPL question: Stockfish 16 and python-chess (2026-12-20) - technical finding, not legal advice
Evidence: source tree at commit 81a32c7 (0.6.0), `git grep`, include list, import table of blackthink.exe.

## Findings
1. **Source of blackthink.exe**: all `#include "..."` are project headers; system includes are the C++ standard library and `<windows.h>`/`<immintrin.h>`. No file in `src/` contains the names Stockfish, python-chess or any other engine, and no copyright/licence header of a third party. No Stockfish code, tables or constants were copied *as far as identifier/name search can show* (this is not a code-similarity analysis). The only mentions in `tests/test_search.cpp` are comments: expected results "cross-checked with Stockfish 16 via python-chess" - positions and numbers, no code.
2. **Linking**: the exe imports only KERNEL32 and the Windows UCRT; no python-chess, no Stockfish library. Statically linked: libc++/libc++abi/libunwind (Apache-2.0 + LLVM exception), mingw-w64 CRT and winpthreads (permissive: ZPL/BSD/MIT-style).
3. **Stockfish 16 (GPL-3.0)** was used as an *external process*: (a) `tools/gen_openings.py` filtered random opening lines by Stockfish evaluation (only the resulting positions are used; the text files contain FEN/move lists only); (b) analysis/cross-checks in tests and recovery diagnostics (`tools/n5_recovery*.py`, `tools/match.py` as optional opponent) - results used as diagnostics, not as training labels. Project rule: no foreign evaluations in training. `nnue_rescore.py` and `nnue_data.py` use *Blackthink's own* engines as teacher.
4. **python-chess (GPL-3.0)** is imported by the Python data/test tools (`nnue_data.py`, `nnue_features.py`, `sprt.py`, `match.py`, `nnue_pack.py`, ...) for board handling and UCI communication. It is not part of the package, and the data tools are not distributed. Using a GPL program to *process data* does not by itself make the data or the net a derivative work; the net contains learned weights from Blackthink's own self-play.

## Remaining uncertainties (for a lawyer, not resolved here)
- Whether positions chosen with Stockfish's help (opening books) carry any claim: the files hold only positions; no copyrightable text was taken. Not in the package anyway (only the net and exe are).
- If the Python tools were ever published, they would need to be GPL-3.0-compatible because of python-chess.
- The similarity audit of the 24 source files against Stockfish and other open engines was not done with tooling (only name/header/include search and a look at the splitmix64/Zobrist constants, which are public-domain algorithms).
- Git history shows authors Claude, Codex, Cola968; copyright status of AI-assisted code is jurisdiction-dependent.
## Conclusion
No source code was taken from Stockfish or python-chess and neither is linked into the release; they were external development tools. Residual risk: low, but unverified legally.
