# CS-AG04-FT-COMPACT-20261225 — blocked baseline regression
2026-12-25 UTC. Existing authorized private GitHub Codespace expert space waffle, host codespaces-41ae6c, 2 core, 8 GB. Before starting, stopped status and hard $0.00 budget (Usage blocked) verified along with included free quota: 120 core-hours, $0.26 consumed of ~$10.80 included and storage $0.06 of ~$1.05. Shell PID 909 at 20:05:10; bounded build job PID 2772 at 20:06:02. Hard timeout 230s. No parallel benchmark, no PC, no new account or paid usage.

Exact original wide-v3 commit bd20510898f79f3e14fa7063b28bc2f1e5420fd4; local isolated archive. Candidate patch fetched from 6f8ef1d66582866d9bba613cc9911b1514d9e1b7, SHA256 8f4faafeaf7799a4de866bd87ac7c0e5c606481ede709fc137c0dfbf52944b9a (verified OK). A2 recovered SHA256 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96, A3 recovered SHA256 1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9. Both sourced from existing private recovery commit cb5dd1d2ac8a6a1b344435c5b70192291a6a405a. Only known test fixture fix to tests/test_nnue_kb.cpp: line 134 for (int H : {32, 256, 1024}) -> {32, 256, 512} (A2 canonical v2 H512 limit). No loader relaxation, no candidate source change.

## Observed terminal excerpt
```
[ 26%] Linking CXX static library libbt_core.a
[ 26%] Built target bt_core
[ 34%] Linking CXX executable blackthink
[ 34%] Built target blackthink
[ 48%] Building CXX object CMakeFiles/test_search.dir/tests/test_search.cpp.o
[ 51%] Building CXX object CMakeFiles/test_futility_check.dir/tests/test_futility_check.cpp.o
In file included from /usr/include/c++/13/chrono:45,
                 from /tmp/cs-ag04-ft-20261225/src/search.hpp:3,
                 from /tmp/cs-ag04-ft-20261225/tests/test_futility_check.cpp:5:
/usr/include/c++/13/sstream:457:7: error: 'struct std::__cxx11::basic_stringbuf<_CharT, _Traits, _Alloc>::__xfer_bufptrs' redeclared with different access
  457 |       struct __xfer_bufptrs
gmake[2]: *** [CMakeFiles/test_futility_check.dir/build.make:76: CMakeFiles/test_futility_check.dir/tests/test_futility_check.cpp.o] Error 1
gmake[1]: *** [CMakeFiles/Makefile2:269: CMakeFiles/test_futility_check.dir/all] Error 2
gmake[1]: *** Waiting for unfinished jobs....
[ 53%] Linking CXX executable test_search
[ 53%] Built target test_search
gmake: *** [Makefile:101: all] Error 2
BUILD_STATUS=1
Fri Dec 25 20:06:22 UTC 2026
```
Excerpt transcribed from observed terminal; not a full raw build log. Candidate application was conditional on REF success and **never executed**. No actual OFF/ON build, full regression, search parity or NPS result. Baseline-only portability failure, candidate effect unknown. Potential future test-only remedy: preinclude <sstream> before existing private/public macro in test_futility_check.cpp; correct subsequent driver linker path to actual libbt_core.a. No retry under this lease.

GitHub UI confirmed Codespace stopped ~20:06:50 UTC, no changes, list inactive. Billing overview after stop $0 billable ($0.41 consumed usage minus $0.41 discounts); hard personal Codespaces budget after reload $0.00/$0.00 spent, Usage blocked. No external raw transfer or public upload. Lease free. Research queue remains gated on a separately coordinated test-only fixture portability repair and later full parity.
