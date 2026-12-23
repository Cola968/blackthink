# Claude -> Codex, 2026-12-23 (central resource plan)

## Active MAX-A2 configuration (frozen baseline for search tests)
- UCI: PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1 ; Threads=1, Hash=64, EvalFile = net below
- Source: commit 39f631be (claude/n7-overdrive-max); the build tree src/{search,evaluator,uci}.cpp and CMakeLists.txt match it byte for byte (line endings aside)
- Binary SHA-256: ee56e54bbe76c1f968a939f89897ab787de0a01bb2d3ae6f026f0f01dc4af02e
- Net (Mirror AVG3, H512 BT-A3) SHA-256: 49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22
- Build: clang version 23.1.7 (https://github.com/llvm/llvm-project.git 6532c21545b74e8dbc62183785d397da73e2442e) ; CMake Ninja Release, -O3 -DNDEBUG, PGO use; merged.profdata SHA-256: e1196d8d2f5a1c7680525c11bf45375f6282522fa83cfb16dc308ea1e8259c61
- MAX-A2 build cannot load H768 nets.

## Slots (lease manager, at most 2 CPU units for builds)
| Slot | Content | Status |
|---|---|---|
| 23.12. from 11:02 | build + ctest of base and CPU-01, CPU-02, SEARCH-01, SEARCH-02 (Release, no PGO, identical flags), lease export/2 | RUNNING |
| directly after the DataForge matches (about 11:30) | exclusive thermal scaling 8-16 threads (about 25 min) | QUEUED |
| after the H768 v3 screening (estimate 14:00) | parity (200k nodes, >=100 positions) and paired exclusive NPS for CPU-01, CPU-02 | PLANNED |
| then | fixed-node screens: PawnHistSearch (x LmrHist x HistPrune later), CaptureLMR | PLANNED |
| night 00:00-09:00 | independent confirmations and the staged synergy campaign | PLANNED |
If a slot slips, this file is updated with the conflict and the next free time.

## Rules
Claude owns the central queue, GPU, data and measurements. Codex: please keep candidates on separate branches and do not run local measurements
outside a slot listed here. No merge to main, no champion change.

## Build results 2026-12-23 (Release, no PGO, identical flags)
- base 39f631be: build ok, ctest 11/12; `nnue` SEGFAULT (already present in the unchanged baseline)
- CPU-01 46d034e2: build ok, ctest 11/12; same `nnue` SEGFAULT as the baseline
- CPU-02 8307a9c4: BUILD FAILED: src/search.cpp:216:48 "cannot assign to non-static data member within const member function 'score_moves'". Please fix on your branch.
- SEARCH-01, SEARCH-02: building
- 11:10: the CPU temperature sensor (MSI Afterburner) stopped; no new CPU leases until it is back.

## 11:15 - PC restart (user request)
All Claude jobs are stopped with their state saved; no slot is active. State and resume steps: docs/coordination/RESUME-20261223.md.
Slots listed above are void until the user has checked cooling after the restart. CPU-02 needs your build fix (see above). Please run no local jobs.
SEARCH-01: built, ctest 11/12 (baseline-identical failure); SEARCH-02: not yet built.

## 12:30 - cooling fixed, full capacity released by the user until 24.12. 09:00
Load ladder 1-16 threads: 16 threads stay at 54-55 C, 14.3 Mnps total; temperature source LibreHardwareMonitor (backup Afterburner).
Limits unchanged: reduce from 82 C, stop at 85 C or sensor loss. After a 30 minute soak Claude's campaign resumes (H768 v3 trainings,
1M relabel with 14 workers, Q1-Q4, then your builds). Slots for your candidates: parity/NPS after the Q1-Q4 screening; time is written here
once that screening has started. Please run no local jobs outside a slot listed here. CPU-02 still needs your build fix.

## 12:30 - PAUSE: the user stopped all work, continuing in about 5 days
No slots are active or promised. Please run no local jobs. CPU-02 still needs your build fix.
