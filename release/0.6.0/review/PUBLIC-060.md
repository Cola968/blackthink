# Blackthink 0.6.0 — public binary review / HOLD
Supersedes private distribution plan for preparation only. Do not ship this review or the private licence.
## Inquiry now — gbanksnz@gmail.com
Subject: Blackthink 0.6.0 — first CCRL Blitz test

Hi Graham,

Would you or a Blitz tester consider Blackthink 0.6.0 for an upcoming single-thread 2+1 gauntlet? We’re preparing a free public Windows x64 release of our closed-source C++20 UCI engine with our own Gen13 c0 NNUE network trained through self-play.

I direct the experiments and decide which changes to keep. AI coding assistants contributed substantially to implementation, debugging and analysis. For opponent selection, the candidate scored 214 wins, 256 draws and 130 losses in 600 internal games at 10 seconds + 0.1 seconds per move. This is not a CCRL rating.

May I send you the permanent download link and checksums once final checks are complete? Is there anything else you need for a first test?

Best regards,
Blackthink Team

## Proposed licence — NOT effective; confirm owner and terms
[Rights holder] grants anyone a non-exclusive, worldwide, royalty-free right to download, install, run and back up the unmodified Blackthink 0.6.0 executable and accompanying Gen13 c0 weights. Independent testing groups may share intact packages internally. Tournaments, live broadcasts and publication of games, results and reviews are expressly permitted. For public distribution link to the official release; no third-party rehosting, resale or distribution of modified copies is granted. No source rights are granted. Third-party terms and mandatory statutory rights remain unaffected. The software is supplied without warranty to the extent permitted by law. Contact: [project contact].

## README / release notes — after approval
Blackthink 0.6.0 | Windows x64 | UCI | Gen13 c0
CPU requirements: [verify exact ISA]. Verify the archive using Get-FileHash -Algorithm SHA256 and compare with [published digest]. Extract the whole archive. In your UCI GUI add blackthink.exe and set EvalFile to the absolute path of blackthink.bnn if needed. Confirm NNUE loading in the log before testing. Use one thread, pondering off, tester-selected hash and neutral openings. Report failures to [contact] with FEN, clock, CPU and UCI log. Human-directed development with substantial AI coding assistance.

## TalkChess — only after public download verification
Blackthink 0.6.0 is available free for Windows x64: [permalink]. This closed-source UCI engine uses our self-play-trained Gen13 c0 network. AI coding assistants contributed substantially to implementation and debugging. We welcome independent 2+1 tests and compatibility reports. Please include the build hash and time control when sharing results.

## Local sign-off
1. Freeze 0.6.0, not N7. Trace Gen13 (134fc41c prefix only) to training records. Record full source, EXE, network and toolchain hashes; verify ISA on another machine.
2. Resolve GEN13-GATES.md provenance and runtime obligations. Obtain matching notices for LLVM, MinGW CRT, winpthreads and other linked components. Approve licence, identity and contact. Remove placeholders.
3. Stage only blackthink.exe, blackthink.bnn, README, approved licence, all notices and SHA256SUMS. Check archive for personal paths. Test from clean Windows folder with spaces and unrelated working directory. Verify uci/uciok, isready/readyok, correct name and net, startpos search, stop, new game and shutdown. Test missing net separately. Recheck SEE, NNUE and stack regression logs. Run 2+1 paired openings; investigate any crash, illegal move or timeout.
4. Sign off exact ZIP digest. Publish only after owner approval in a separate binary-only repository. Verify anonymous download and digest; never make development repository public.
5. Reply in same thread: “Hi Graham, the verified release is now available: [URL]. ZIP SHA-256: [digest]. CPU requirements: [ISA]. Please use 0.6.0 with the supplied Gen13 c0 network. Thank you, Blackthink Team.”
