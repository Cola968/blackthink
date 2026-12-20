# Blackthink 0.6.0 — private submission checklist

Do not publish this working file or send before final approval.

## Email draft
Subject: Blackthink 0.6.0 – first CCRL Blitz testing request

Hi Graham,

Would you be interested in testing Blackthink 0.6.0 for CCRL Blitz on one thread? It's my first public release, a closed-source Windows x64 UCI engine written in C++20. I developed it with help from AI coding assistants. The included NNUE is Blackthink's own Gen13 network, trained on self-play.

In my internal gauntlet at 10 seconds plus 0.1 seconds per move, Blackthink scored 342/600 against Stash 33, Zangdar 2.30, Drofa 4.1.0, Cadie 2.1, Black Marlin 5 and Princhess 0.19.0. I'd be happy to share the PGNs.

Release: [verified public release URL]
Archive SHA-256: [final digest]

Please keep blackthink.bnn beside blackthink.exe. The engine loads it automatically; a warning means it has switched to a much weaker classical evaluation.

Thanks for considering it!
[approved signature]

## Before sending
- Verify recipient from a current public source, confirm author/contact and approval to send.
- Resolve rights holder, licence terms, training restriction, applicable law, provenance and notices. No placeholders.
- Pass release regressions (SEE, NNUE, stack), scalar/SIMD parity and stability. Check runner TC parsing: --tc 2+1 is not proof of 120+1 seconds. Verify PGN TimeControl and clocks. Report actual TC, 150 reversed pairs, errors, timeouts and fallback warnings. Reassess 3h lease for longer runs.
- Freeze Gen13 c0 and release exe; regenerate internal checksums before packing. Compute final ZIP hash externally: Get-FileHash .\Blackthink-0.6.0-Windows-x64.zip -Algorithm SHA256
- Verify downloaded archive hash and fresh extraction, UCI, EvalFile autoload, licence and privacy. Attach ZIP only to public binary release. Check anonymous access. Update README from future tense.
- Keep PGNs private until checked for local paths and identifiers. Never attach source or other networks.
