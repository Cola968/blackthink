# Search Concepts: Blackthink and Public Engines

Conceptual source review on 2026-12-20; no third-party implementation text or constants copied into Blackthink.

| Engine / source | Publicly visible concepts relevant here | License note | Blackthink implication |
|---|---|---|---|
| Stockfish search.cpp/history.h | Layered move ordering and histories; multiple correction sources; LMR changes by PV/cut context and TT state; continuation updates after outcomes. | GPL-3.0. No code copied. | Compare information flow and update eligibility, not constants. Blackthink already has butterfly, 1/2-ply continuation, capture, correction and LMR context. Test interactions, do not add duplicate tables. |
| Berserk search.c | Precomputed logarithmic LMR adjusted by history, PV, improving, killer/counter, check, cutnode and TT depth; ProbCut has a TT gate. | GPL-3.0. No code copied. | Checklist for modifier ordering and bound reasoning, not parameter values. |
| Ethereal search.c | Alpha-beta plus NNUE; project documents open development/testing through OpenBench and versioned releases. | GPL-3.0. No code copied. | Supports separated one-factor screens and game confirmation. |
| Obsidian | Public UCI engine and architecture-specific builds, with PGO/build choices described in README. | GPL-3.0. No code copied. | Benchmark architecture builds and PGO independently, not as assumed NPS. |
| Alexandria | Public bitboard engine; source and network/data licensing discussed separately in project README. | GPL-3.0 source; network/data have separate terms. | Keep weights and dataset licenses separate from algorithm research. |
| RubiChess | Public engine describes CPU-specific x86 builds including AVX2/BMI2. | GPL-3.0. No code copied. | Benchmark explicit Zen-3-capable builds while retaining a portable build. |
| Viridithas | Current public project is AGPL-3.0-only; source and network assets are separately hosted/licensed. | AGPL-3.0-only; older <=20 releases were MIT per project README. | Pin exact version/license before deeper source review; this report uses concepts only. |

## Primary links

- Stockfish: https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp ; https://github.com/official-stockfish/Stockfish/blob/master/src/history.h ; license https://github.com/official-stockfish/Stockfish/blob/master/Copying.txt
- Berserk: https://github.com/jhonnold/berserk/blob/main/src/search.c
- Ethereal: https://github.com/AndyGrant/Ethereal/tree/master/src
- Obsidian: https://github.com/gab8192/Obsidian/tree/master/src
- Alexandria: https://github.com/PGG106/Alexandria
- RubiChess: https://github.com/Matthies/RubiChess
- Viridithas: https://github.com/cosmobobak/viridithas

Default branches move. A future deep comparison must record exact commit SHAs. License metadata here is informational; Blackthink remains closed-source, and no GPL/AGPL source may be translated or copied.

## Pinned review scope — 2026-12-20 15:47 CET

The following upstream refs were resolved from GitHub immediately before this note. These are comparison pins, not implementation dependencies:

| Project | Reviewed source at pinned commit | License metadata | Concrete observation / scope |
|---|---|---|---|
| Stockfish | [search.cpp](https://github.com/official-stockfish/Stockfish/blob/a7af0dc93bb5091a3b9096d169a8877c2a49383d/src/search.cpp), [history.h](https://github.com/official-stockfish/Stockfish/blob/a7af0dc93bb5091a3b9096d169a8877c2a49383d/src/history.h) | GPL-3.0 | Search has an explicit “supports eval adjustment” check requiring a TT bound in the direction of the static evaluation delta; history header groups multiple correction sources and continuation history. Compare eligibility/information flow only. |
| Berserk | [search.c](https://github.com/jhonnold/berserk/blob/3e3c96b742df1376ae9366bf83dbf2fcd057731c/src/search.c) | GPL-3.0 | Search precomputes logarithmic LMR and gates ProbCut using TT depth/score. The exact scoring inequality differs from Blackthink and is not evidence that either implementation is correct or stronger. |
| Ethereal | [search.c](https://github.com/AndyGrant/Ethereal/blob/0e47e9b67f345c75eb965d9fb3e2493b6a11d09a/src/search.c) | GPL-3.0 | Search precomputes LMR and late-move-pruning tables; this is a design reference only. No constants copied. |
| Obsidian | [repository at pinned main](https://github.com/gab8192/Obsidian/tree/720614a61ed6201037516d555f0bd2f7e5aeae3c) | GPL-3.0 | Pin and license verified. This turn did not perform a full search-file review; no search-architecture claim is made here. |
| Alexandria | [repository at pinned master](https://github.com/PGG106/Alexandria/tree/5df088e71875390566fe266600686a89dfe63e91) | GPL-3.0 | Pin and license verified. Full search-file review remains open. |
| RubiChess | [repository at pinned master](https://github.com/Matthies/RubiChess/tree/263f15d7960eb32b45ce1a06fbe64d750729803f) | GPL-3.0 | Pin and license verified. Full search-file review remains open. |
| Viridithas | [repository at pinned master](https://github.com/cosmobobak/viridithas/tree/9c1dc8811b58550ba30543461c4ada64f22cebe8) | AGPL-3.0 | Pin and license verified. Full search-file review remains open. |

All external observations above are conceptual reading only. No source or constants were copied or translated into Blackthink. License metadata is informational; Blackthink's closed-source licensing decision remains separate.

## Scope correction

The prior matrix's references to concepts for Obsidian, Alexandria, RubiChess, and Viridithas should be treated as repository-level orientation, not as a completed source-level search audit. Their detailed search implementations still require a separately pinned file review. The highest-confidence technical comparison from this pass is limited to the three pinned search/history files above.
