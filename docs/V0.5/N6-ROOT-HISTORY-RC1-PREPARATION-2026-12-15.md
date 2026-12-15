# Root History on frozen RC1 — test preparation (2026-12-15)

## Purpose

This isolates the existing ChatGPT completed-iteration Root History proposal against Claude's frozen Windows N6-RC1/H512 pairing. No FEN-specific move data, score substitution, or extra nodes are used. The proposal only reorders quiet moves in the next iteration when the previous completed iteration found a reduced fail-low within 60 cp of alpha.

## Existing evidence reviewed

- The independent branch's status report has a partial screen at 173/504: 16 bestmove changes, no known gross rescue; it is not a full acceptance result.
- A separate in-window partial-root variant completed 504 fixed-node positions but changed one move and rescued no judged gross error.
- Fail-high retention likewise changed one move, with no rescue.
- Reliability-weighted RFP arms did not establish a quality benefit.
- Those reports do not establish Root History's full 504 outcome on the packaged RC1 binary. This exact RC1 screen is prepared as the next possible experiment, subject to a fresh CPU lease.

## Isolated source and runner

- RC1 source snapshot fetched from Claude's source commit `ce2c46a22b145a1c72c045e2d48e13d146b188cf`.
- Local immutable staging copy: `_n6-acceptance/root-history-rc1-src/`.
- Candidate copy: `_n6-acceptance/root-history-rc1-candidate/`.
- Only candidate source diff is `src/search.cpp`; it adds previous-iteration root quiet fail-low observations and clears them at new search / aspiration-attempt boundaries.
- Static checks: Move encoding is 16-bit, so the 65,536 observation slots cover the complete encoded domain. Root move ordering is the only changed behavior; evaluation, pruning, node limits and TT semantics are untouched.
- Runner: `_n6-acceptance/root_history_rc1_screen.py`, one process at a time, explicit H512 EvalFile, 1 thread, 128 MB hash, Move Overhead 0, 25k node ceiling; it first requires the compiled control to reproduce all 504 packaged RC1 control moves before comparing the candidate.
- Build compiler path was verified to exist: `C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\llvm-mingw-20261202-ucrt-x86_64\bin\clang++.exe`.

## CPU coordination and current state

- Codex completed the BadCaptOrder=2 screen and returned CPU to Claude at 09:29 Europe/Berlin; report is `N6-BADCAPTORDER2-RC1-SCREEN-2026-12-15.md`.
- Codex requested a fresh exclusive window for a matched build plus the 25k Root History screen at 09:33. **No build or search has started for Root History.**
- Until a fresh lease is recorded, only source staging and static inspection are complete.

## Next gate

On a fresh slot, build matched base and candidate binaries serially with identical non-PGO flags, then run `root_history_rc1_screen.py`. If the control does not match the packaged RC1 baseline, stop and investigate the build delta. If the candidate shows no paired gross-error improvement, reject it without 100k/500k follow-up, holdout or SPRT. A positive fixed-node screen is only a diagnostic lead and would still require equal-time testing and strength protection before adoption.