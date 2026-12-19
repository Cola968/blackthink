# Licence and redistribution review for Blackthink 0.6.0 (staging) — 2026-12-19. Technical record, NOT legal advice. Nothing is declared "cleared".
Inputs read: `LICENSE.TXT` of llvm-mingw 20261202, `docs/V0.5/LICENSES.md`, `release-candidate-v06/package/LICENSE-NOTICE.txt`, import table of the exe (`llvm-objdump -p`), source includes.
| # | Component | Where it is in the package | Licence found | Obligation for binary redistribution (as far as I can tell) | Status |
|---|---|---|---|---|---|
| 1 | Blackthink source, `blackthink.exe` | exe | project licence **undecided** (AGENTS.md); owner says closed source | need own terms (EULA / test licence); no copyright header/licence file in the package until decided | **OPEN – owner decision L1** |
| 2 | Network `blackthink.bnn` (A11W) | bnn | own data, own labels (LICENSES.md); no third-party nets | follows project licence; provenance statement | provenance recorded in project docs, **final-run audit not repeated**; legal question about tooling (row 7) open |
| 3 | libc++ / libc++abi / libunwind, static | exe | Apache-2.0 with LLVM Exceptions (file present) | the LLVM exception waives the attribution/licence-text conditions for object-code distribution; keep the notice anyway | text found, **legal assessment not done** |
| 4 | mingw-w64 CRT / winpthreads, static (`-pthread`) | exe | upstream texts read 2026-12-19 (ZPL-2.1-style, MIT, BSD, ISC-style, Sun/gdtoa notices; Wine-derived LGPL headers); files are NOT in the toolchain folder | **notices must be reproduced when distributing the binary** (stated in COPYING.MinGW-w64-runtime); which parts are linked is unknown | **OPEN: verbatim upstream notice file must be added to the package (needs owner OK to ship it; I have the URLs and summaries, not yet the verbatim files); legal assessment not done** |
| 5 | Windows UCRT `api-ms-win-crt-*`, `KERNEL32.dll` | dynamic system imports (exe imports exactly these, 13 DLL names, no vcruntime/libc++/winpthread DLL) | Microsoft system component | no redistribution, none shipped | none known; availability on old Windows unverified |
| 6 | Third-party source in `src/` | exe | project record: none bundled | n/a | **file-by-file audit not done** |
| 7 | Training/data tools (PyTorch, NumPy permissive; python-chess GPL-3.0 in tools; Stockfish 16 GPL for opening selection only; CUDA runtime proprietary on the training PC) | not in package | various | none for the exe; whether GPL tooling touches the network/openings is a **legal question** (labels are numbers produced by Blackthink's own search) | **OPEN – owner/legal L2** |
| 8 | Opponent engines (Stash, Koivisto, N5.1, LLM engines) | not in package | – | used only as test opponents / analysis; never in training data (owner rule) | n/a |
| 9 | Opening books (`balanced_8ply.txt`) | not in package | positions chosen with Stockfish 16 filter, positions only | none for the package | listed only |
## Drafts prepared
`release/0.6.0/LICENSE-TEST-DRAFT.txt` (private test licence for a CCRL tester, with owner placeholders), `release/0.6.0/THIRD-PARTY-NOTICES.txt`. Both are marked draft/unapproved and state the open items.
## Needed from the owner
L1 licence text; L2 legal advice on GPL tooling vs network/openings (or accept the risk consciously); L3 copyright holder name and contact; L4 permission to fetch the mingw-w64 licence texts from the toolchain sources.
