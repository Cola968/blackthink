# Blackthink N2 measurement archive

This publication contains the complete N2 output generated on 2026-12-08: all 45,000 self-play game files, the filtered one-million-position dataset and BTDATA pack, training/export checkpoints, the NNUE network, validation/audit output, all three time-control PGN/state/log sets, and reports. The eight lossless archives are all below GitHub's 100 MB per-file limit. Extract each archive at the repository root; the measurements restore under `outputs/n2-2026-12-08/`.

The original checksum manifest contains 45,078 hashes: 45,065 checked N2 output files plus 13 N1/engine/source inputs. Those input contents are intentionally not included in this public archive. Their SHA-256 values are preserved in `INPUT-HASH-REFERENCES.txt`; the complete N2 output artifacts are preserved. The report file and two manifest files are intentionally excluded from their own checksum list to prevent recursive hashing. The detached checksum for `artifact-checksums.sha256` is `c75015326c88ba286c656bfee615a4c185e4d91f817a9384f541c1c553f749e4`.

The comparisons in `N2-RESULTS.md` are relative to the locally rebuilt SEEQ binary. They are not a CCRL rating. That report's original publication note predates this archive.
