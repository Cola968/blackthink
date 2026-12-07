# Blackthink — CCRL submission dossier (private / draft)
Prepared 2026-12-07. No public submission yet. Goal: independent CCRL Blitz rating for the first verified stronger NNUE release, not a self-assigned world rank.

## Frozen reference
* SEEQ V0.4: source 8b3ed66a83bcc50960bb40589b2a62865c8a02c1; release naming baseline 916d339, bench depth 5 = 55472.
* Earlier Windows binary SHA-256: 30bccc09ac45ccdd0620719dcb10754ad57aa75afdb523afc99adc0156dc6149 (not the future release binary).
* Independent f1 vs SEEQ: 800 games, 3+0.03, 218/360/222 W/D/L, -1.7 Elo [-19.6,+16.1], inconclusive. SEEQ selected.
* Experimental CCRL Blitz anchored calibration of SEEQ: 1908.4 Elo, 95% interval [1802.0,1994.7], 100 games, 5+0.05, Linux cloud hardware. Not official CCRL Elo; time control and hardware differ, systematic uncertainty not covered by interval.
* V0.5 work: claude/nnue-v05 a0700a878a4e753ade23b7d69c19833d2a7b0e85, no accepted trained net at preparation time.
* Evidence: [calibration](https://github.com/Cola968/blackthink/blob/b7978fc4381f367347351bd287ad3f7ff91ffe19/docs/test-logs/calibration/v04-seeq-20261207/REPORT.md), [acceptance](https://github.com/Cola968/blackthink/blob/f818693197e2e0caf13ba967168a775c91eed173/docs/reviews/V0.4-INDEPENDENT-ACCEPTANCE.md).

## Release gates — complete before external distribution
- [ ] Identify exact accepted NNUE candidate and source/tree hash, training data provenance, weights hash and default network. Do not substitute an untrained pilot or an inconclusive candidate for the release.
- [ ] Compare against frozen SEEQ under preregistered conditions, independent fresh openings and multiple time controls. No correctness/stability regressions; record all inconclusive and rejected patches. No claiming zero statistical risk.
- [ ] Freeze version, UCI identification and default options. Test clean Windows x64 AVX2 Release build plus optional generic x64 if supported. Re-run CTest and necessary sanitizer/NNUE checks. Verify UCI handshake, clock control, Hash, Ponder off, clean stop/quit, no missing runtime DLLs (including libunwind.dll), no network or credentials needed. Do not kill unrelated live Lichess or training processes.
- [ ] Run clean-directory smoke matches through a UCI tournament runner on the exact packaged executable and weights; record checksums, compiler version, flags, CPU requirements, benchmark count, PGNs and failure counts.
- [ ] Resolve distribution permissions (project license undecided, private source remains private). Audit dependencies and training data/model rights; owner approves final binary-only redistribution terms. Include relevant notices. Do not upload source, secrets, private paths, raw licensed data, or other repository files inadvertently.
- [ ] Package `Blackthink-<version>-windows-x64-avx2.zip` containing executable, embedded network or required relative-path network file, README with install/UCI instructions/options and CPU requirements, licenses/notices, CHANGELOG and SHA256SUMS for payload. Publish ZIP checksum separately. Verify clean extraction and hashes. No GPU required for CPU UCI release.
- [ ] Use owner-authorized public binary distribution; do not make the existing private GitHub repo public. Verify anonymous download of exact ZIP and checksum. Private GitHub release alone is not accessible to testers.
- [ ] Contact CCRL testers once the package is available, not every experimental net. No obligation to test or guaranteed schedule. Obtain a public thread/contact record before declaring submitted.
- [ ] Track official entry in CCRL Blitz, recording date, engine version, CPU count, games, rating, uncertainty and link. Keep CCRL 40/15 and Lichess ratings separate.

## Contact route
Official site https://computerchess.org.uk/ ; official methodology: https://www.computerchess.org/about.html ; public community https://talkchess.com/. CCRL testers select engines and publish ratings from their own games (100+ games for saved ratings per current site). CCRL Blitz is 2+1 normalized to i7-4770K with Stockfish 10 benchmark. Ask for Blitz first and 40/15 later if interested. Verify current forum location and account requirements at submission.

## English forum draft — NOT POSTED
**Subject:** Blackthink — new independent UCI engine (CCRL testing request)

Hello,

I would like to introduce Blackthink, an independently developed C++20 UCI chess engine. The project uses alpha-beta/PVS search and efficient CPU evaluation, with work on an original NNUE network. It has been developed with AI-assisted coding and independently checked regression and match tests.

I would appreciate consideration for CCRL Blitz testing of the stable release below.

- Version / UCI ID: [verified release]
- Author: [owner-approved public name or handle]
- Availability: [owner-approved distribution terms; source currently private]
- Platform: Windows x64 AVX2, [verified thread count, runtime requirements]
- Download: [verified anonymous public ZIP URL]
- SHA-256: [ZIP hash]
- Evaluation network: [embedded/file, checksum or classical]
- Approximate strength: [latest qualifying evidence with conditions; explicitly not an official CCRL rating]
- Options: [verified UCI handshake; Ponder off for testing]
- Lichess bot: https://lichess.org/@/Blackthink

Thank you for your time. I would be happy to provide a compatible build or help reproduce any issues.

## Submission status
Prepared only. No release ZIP, anonymous public download, license decision or accepted V0.5 strength result yet. Do not claim an official listing or send the draft with placeholders.
