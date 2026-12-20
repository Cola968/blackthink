# Blackthink 0.6.0 / Gen13 c0 — HOLD (20 Dec 2026)
Internal review only. No permission to distribute or contact anyone.
## Eligibility inquiry (unsent)
Hi Graham, would a CCRL Blitz tester consider Blackthink 0.6.0, a Windows x64 UCI engine developed with substantial LLM assistance? We propose private distribution of the executable and Gen13 NNUE network within the CCRL testing group, with public games, broadcasts, ratings and reports allowed. Would you require a public binary download or named author details beyond the public credit Blackthink Team? Thanks, Blackthink Team
## Before transfer
- Record response and authorized recipients. If public download required, obtain new owner decision and terms; do not reuse private licence.
- Confirm licensor identity, contact and grant for both files. Preserve third-party rights. Check broadcast wording.
- Replace A11W record with Gen13 c0 full SHA256 (prefix 134fc41c), teacher chain, opening sources, training inputs and redistribution review.
- Record final EXE hash, source commit, toolchain archive hash, imports and linker map. Check actual static libraries, not imports alone.
- llvm-mingw 20261202 corresponds to LLVM 23.1.7. Verify actual build. Preserve matching LICENSE.TXT. Resolve mingw-w64 revision from build recipe and build evidence. Include applicable original COPYING.MinGW-w64-runtime and mingw-w64-libraries/winpthreads/COPYING notices, check additional linked files and header exceptions. No master substitution.
- Run clean Windows extraction test without toolchain, verify network loaded from foreign working directory, UCI identity, legal moves, clock handling at 2+1 and regression logs for exact release hashes. Inspect final archive; no tools, games or private paths.
## Evidence
https://talkchess.com/viewtopic.php?t=84505
https://talkchess.com/forum/viewtopic.php?p=1001028
https://github.com/mstorsjo/llvm-mingw/releases/tag/20261202
See docs/V0.5/CCRL-LICENSE-REVIEW.md (older network).
