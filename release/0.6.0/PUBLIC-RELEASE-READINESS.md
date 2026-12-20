# Blackthink 0.6.0 - public binary release readiness (2026-12-20, 23:30)
Status: **local release candidate built; NOTHING published, sent or shared.** Technical record, not legal advice.
Source branches read: review/ccrl-private-060 (PUBLIC-060.md, GEN13-GATES.md, CCRL-LICENSE-REVIEW.md).

## Release path (local)
`gen2-run/release-public-060/Blackthink-0.6.0-Windows-x64.zip` (4,498,632 bytes; rebuilt 2026-12-20 with LICENSE.txt, forward-slash entries)
ZIP SHA-256 `be876af71582a2ec965d8094b8db622bc8c7fbac21e81577238fd21e3124cd7d` (candidate; changes if any file changes).
Contents: blackthink.exe 1,751,552 B `197abac0aa24a06c533e0bd2cbaf4c6dd0a08f6129b496b570978d4555b1f197`; blackthink.bnn (Gen13 c0) `134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96`; README.txt; THIRD-PARTY-NOTICES.txt; licenses/ (5 files); SHA256SUMS.txt. LICENSE.txt is a DRAFT with placeholders (rights holder, contact, governing law).
Public docs drafts (not in the ZIP): `gen2-run/release-public-060/public-docs/` (10 English drafts).

## Checklist
| Item | Result | Evidence / note |
|---|---|---|
| R1 freeze: 0.6.0 + Gen13 c0, no N7 changes | PASS | frozen-gen13c0.json: source commit 81a32c7644f8645c295ed02140101537baaea47a, exe/net hashes above |
| R1 toolchain/flags documented | PARTIAL | llvm-mingw 20261202, clang 23.1.7, generic x86-64 (no -march, no LTO/PGO); the exact CMake flags are in the build dir, not yet copied into this report; toolchain archive hash not recorded (archive not kept) |
| R1 portable AVX2 build | PASS (design) / OPEN (test) | no machine-specific flags; AVX2 kernels are chosen at run time via cpu_supports, scalar fallback exists; scalar path and other CPUs NOT tested (only Ryzen 7 5700X) |
| R2 dependency analysis of exe | PASS | 13 DLL imports: KERNEL32 + api-ms-win-crt-* only (system); libc++, mingw CRT, winpthreads linked statically |
| R2 original licence texts | PASS (obtained) | LLVM LICENSE.TXT from the toolchain; mingw-w64 revision 44440eaf... taken from llvm-mingw 20261202 build-mingw-w64.sh, texts downloaded from exactly that revision (4 files). Download hashes are in the package SHA256SUMS |
| R2 Gen13 provenance | PARTIAL | generation chain 6-13 in auto/state.json (own self-play, own labels, teacher = previous own net); full data-manifest trace to the final training sets still to be written |
| R2 dev tools separated | PASS | python-chess (GPL tools), Stockfish 16 (opening filter only), PyTorch/CUDA not in package |
| R2 source audit for foreign code | OPEN | file-by-file audit not done (L-item 6) |
| R3 UCI id / uciok | PASS | `id name Blackthink 0.6.0` |
| R3 EvalFile / autoload from foreign cwd | PASS | cwd C:\Windows: net found beside exe, score 36 cp = with explicit EvalFile |
| R3 path with spaces | PASS | tested in `bt rel test ...\dir with spaces` |
| R3 missing / corrupt / truncated net | PASS | clear "rejected, using classical evaluation" message, engine keeps playing; missing net next to exe: warning |
| R3 Threads/Hash/clocks/movetime | PASS (smoke) | Threads 2, Hash 64, wtime/btime/inc and movetime return legal bestmoves |
| R3 SEE/NNUE/stack regression on exact release build | PARTIAL | gen13 R0 vs A8F: +79.5 [+59.1,+100.6] (400 games, 0 forfeits); R3 vs N5.1: +244.9 [+214.4,+279.1], 0 forfeits (internal). Stack-size fix is test-only; exact-hash ctest rerun not done |
| R3 2+1 colour-swapped stability | BLOCKED | needs exclusive CPU window; planned after the night queue (from 09:20) |
| R3 crashes/illegal moves/timeouts | none observed in the above; full log pending the 2+1 run |
| R4 package | PASS (candidate) | only the allowed file types; no personal path strings found in exe/bnn/text files |
| R5 public docs | DRAFT | 10 documents, AI use stated without percentages, 3332 Elo not used as a rating claim |
| Release approval / licence | BLOCKED | owner decisions below |

## Supported CPUs
64-bit x86 Windows. Verified: AMD Ryzen 7 5700X, Windows 11. Not verified: Intel, no-AVX2 CPUs, Windows 7/8.1.

## Open licence questions
L1 licence text and rights holder name/contact (placeholders). L2 legal view on GPL tooling (python-chess, Stockfish 16 as opening filter) vs net/openings. L3 copyright holder. L4 source-file audit. mingw-w64 repo-wide COPYING mentions BSD/LGPL parts: confirm that none of them is linked (not analysed at object level). Network trained with PyTorch/CUDA: no known obligation, not legally reviewed.

## Owner decisions still needed
Licence terms and name; publication location (separate binary-only repository, as proposed); contact address; permission to send the CCRL inquiry; final approval of the exact ZIP digest.

## Earliest realistic date (estimate, not a promise)
After the 09:20 exclusive window on 2026-12-21: 2+1 stability run (~2-3 h), then owner decisions. Realistic earliest publication: 2026-12-21 evening if the owner approves terms that day; otherwise the day of approval.

## Update 2026-12-20 night (owner decisions received: freeware closed source, "Blackthink Team", repo `blackthink-releases`)
| Item | Result | Note |
|---|---|---|
| Final licence text | DRAFT READY | `release/0.6.0/public/LICENSE.txt` (freeware, redistribution of the unmodified archive allowed, no source, no reverse engineering, no use of the net for training other nets - **owner to confirm clause 3**); placeholders remain |
| Package re-check with licence | PASS | ZIP extracted to a path with spaces, SHA256SUMS 0 mismatches, UCI from foreign cwd, NNUE loaded without warning |
| GPL question | DONE, residual uncertainty | `public/GPL-ANALYSIS.md`: no code from Stockfish/python-chess, nothing linked; both were external dev tools |
| Own-source provenance | PARTIAL | `public/SOURCE-PROVENANCE-AUDIT.md`: no copyright text or foreign names, no non-std includes; no similarity tool run |
| Gen13 data provenance | DONE (reconstructed) | `public/GEN13-PROVENANCE.md` (gens 6-13, packs, hashes); lineage before h512-c only referenced to V0.5 docs |
| Licence notices vs build | PASS | exe imports / static libs match the notices (LLVM, mingw-w64 rev 44440eaf, winpthreads); object-level check that no LGPL/BSD parts are linked was not done |
| Scalar path | OPEN | no UCI switch in the release exe; `tests/test_nnue.cpp` compares SIMD and scalar (set_simd_enabled); to be run on the exact source in the morning window |
| Final SEE/NNUE/stack regression on exact build | OPEN | queued for the morning (CPU quiet); known: `nnue` ctest fails only on a stale bench node-count reference (same on baseline) |
| 2+1 stability | PREPARED | `tools/n7_release_stability_2p1.py` is waiting (pid in log); starts after the FastCheck/PGO TC matches, 150 pairs colour-swapped vs the A11W package, exclusive |
| CCRL inquiry | DRAFT, NOT SENT | `gen2-run/release-public-060/CCRL-INQUIRY-DRAFT.md` |
| Local public repo | PREPARED | `gen2-run/release-public-060/blackthink-releases` (git, no remote, no binaries committed; ZIP goes in as a release asset) |
Note: git will convert the repo texts to CRLF on Windows checkouts; the ZIP keeps the original bytes and is the reference for the licence-file hashes.
Evening target (2026-12-21): feasible only if the 2+1 run, scalar and regression tests pass and the owner confirms licence, rights holder, contact and the final ZIP digest.
