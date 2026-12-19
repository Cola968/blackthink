# Blackthink v0.6 Preview — changelog (candidate draft)

This is a candidate summary, not a release claim. Items below are inherited from the frozen N6 release-candidate source/report and must be reconfirmed against the final binary.

## Candidate contents relative to the V0.4 baseline

- N6 H512-A10W neural evaluation; network SHA-256 is recorded in the release manifest.
- Singular Extensions enabled by default in the preview candidate.
- UCI engine name updated from the stale 0.4 identifier to “Blackthink N6 v0.6 Preview”; this source/test change still needs runtime verification.
- Search correctness fixes recorded by the existing N6 candidate report: repetition-sensitive QSearch mate-score reuse; pinned-piece SEE recapture handling and capture-promotion exchange value; protection against pruning checkmating moves; Rule-50 safeguards for RFP/NMP; recognition of same-colour-square bishop-only dead positions; root search at halfmove 100; automatic adjacent-network lookup.
- Fixed UCI tester waits for the expected terminal token before exiting; the previous piped `go nodes` + immediate `quit` gate is not used.
- Release packager blocks archive creation when required handshake, network parity, or classical-fallback checks fail.

## Not release-confirmed

The QA integration changes have not been built or tested. PGO/AVX2 binary hashes, Linux support, final CTest results, external rating, license and deployment approval remain open.
