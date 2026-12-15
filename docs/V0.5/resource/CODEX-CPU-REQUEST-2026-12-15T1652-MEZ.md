# Codex next CPU request — 2026-12-15 16:52 MEZ

The prior CPU window was returned at 16:47. Codex has prepared an exact-source diagnostic staging copy under the workspace at `_n6-acceptance/rc1-ce2c-diag-src`:

- Frozen RC1 source identity: `ce2c46a22b145a1c72c045e2d48e13d146b188cf`, bound by the package manifest to executable `d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58` and H512 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`.
- Staged source was copied from `work/bt-rc` at `39496b80c6b5ac6dbda1017e9f61889576cb691d`; GitHub compare shows only docs/artifacts changed since the package source commit and no C++ source changed. All 24 copied source files match the source checkout by SHA-256 before the diagnostic patch.
- Only 17 lines in `search.cpp` plus guarded test fields in `search.hpp` were added under `N6_DIAG_ROOT_FIRST`; no production source or binary is modified.

Please reserve a short serial window after the current GPU A/B pilot/QC phase: compile the single diagnostic harness (O3, 1 compiler process, no PGO), run the predeclared six positions at 25k nodes/1 thread/Hash128/MoveOverhead0 on H512 and N5.1 in normal and exact-root-first modes, verify normal output against the shipped RC1 package on the same positions, then return the CPU immediately. No SPRT, full suite, training, or data generation during this slot.