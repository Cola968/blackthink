# E082 — pinned baseline dependency block; no candidate result
2026-12-25 UTC. Existing authorized private Codespace expert space waffle, host codespaces-41ae6c, 2 core, 8GB; shell PID1697 at20:49:57Z. AG09 independently verified stopped/hard $0 usage blocked and free quota immediately before lease. No extra account, no external dataset/network transfer, no PC, no production.
Strict setup in /tmp/ag04-e082.aZkLsz from git archive exact bd20510898f79f3e14fa7063b28bc2f1e5420fd4; clean existing branch. All 4 actual SHA checks PASS:
- compact patch 8f4faafeaf7799a4de866bd87ac7c0e5c606481ede709fc137c0dfbf52944b9a (6f8ef1d66582866d9bba613cc9911b1514d9e1b7)
- A2 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96
- A3 1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9 (both cb5dd1d2ac8a6a1b344435c5b70192291a6a405a)
- original nnue.cpp 1ba93b87a1f1d2bc3d47acccc1212a8a0fa30df1905976137c573a8f8715f10d.
Test-only identical setup in isolated REF/copied CAND: preinclude <sstream> before private/public macro in test_futility_check.cpp, known A2 canonical H512 limit fixture in test_nnue_kb.cpp ({32,256,1024}->{32,256,512}); no production files changed. Candidate patch dry-run both src/nnue.hpp/cpp passed; patch not applied. 
Actual baseline job PID2324 start20:50:26Z, timeout420s, Release, two cores, ulimit stack65536, CMake full build PASS (including futility_check). CTest registered 13 nonresource tests; 12 of 13 statuses observed by ~20:51:29Z, 11 pass, one failure SEE at 0.20s:
```
Traceback (most recent call last):
 File "/tmp/ag04-e082.aZkLsz/REF/tests/test_see.py", line 12, in <module>
  import chess
ModuleNotFoundError: No module named 'chess'
```
Observed remaining test nnue still running; no claim it passed. Baseline REF.log SHA before shutdown 2ef3fa4a7875c22bfa9525853e8762a3a14640b227d3cbcecc755435fbbb289c (transcribed terminal). Prior compiler-only blocker resolved; new baseline dependency failure does NOT measure compact candidate. No candidate OFF/ON compile, no real search comparisons, no timing. Fail-closed: no retry or installation. 
Exact parent PID2324 and process group2335 (timeout2335, ctest2336, test_nnue3170) terminated by20:51:56Z; ps all absent, git status --short empty. Provider stop invoked immediately. Dashboard inactive, No changes, Last used, no Stop action; Codespace tab displayed stopping. Refreshed billing net $0 (gross $0.41 entirely discounted), exact hard $0.00/$0.00 Usage blocked. No relaunch.
Status: E082 BASELINE_BLOCK_DEPENDENCY, 0€ charge, no NPS/Elo result. No more retry tonight.
