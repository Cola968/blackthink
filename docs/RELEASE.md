# Release and CCRL readiness

**Status: not certified.** Do not infer a publishable engine from development reports. CCRL testing is discretionary and local estimates are not official ratings.

## Required evidence

- [ ] Freeze source commit, executable and NNUE SHA-256 values, architecture, defaults and reproducible build.
- [ ] Validate UCI protocol, clean startup and network loading with the *exact* candidate.
- [ ] Run mate, stalemate, repetition, 50-move, time-control, bullet and multithread regressions.
- [ ] Record paired-match strength, uncertainty, timeout/forfeit counts and non-regression comparisons.
- [ ] Test the zip on a clean supported Windows system and document CPU and DLL requirements.
- [ ] Resolve license and attribution for compiler/runtime components and network provenance.
- [ ] Stage only approved files in a versioned archive with README, install notes, notice and checksums.
- [ ] Obtain explicit owner permission before distributing, contacting testers or publishing any link.

Review [calibration prerequisites](calibration/PREREQUISITES.md) separately. Keep training output, unreleased networks, internal data and developer workspace paths out of the tester archive.
