Root-only port of the repository's own 9a961d5 adapter, on N4 safety #22.
No old Threads option. Defaults empty path, depth 1, rule50 true. Probe depth
is a root request threshold (not an in-tree probe). No root probing for
searchmoves, fixed nodes, mate, infinite, or ponder. Null/missing/rejected
files fall back to ordinary N4 search without TT side effects.
Rule50=false is a research-only non-FIDE ranking, never deploy it.
No external source vendored; optional previously reviewed MIT Fathom local
dependency as documented in the old adapter report. No external weights/labels.
Build with BT_FATHOM_DIR; leave unset for a no-dependency build.
Structural checks catch wrong headers, truncation detectable by file size,
missing pairs; they cannot prove arbitrary payload integrity. Require trusted
SHA256 originals and actual probes before production; a matching header
alone does not certify a tablebase. Directory is single, not a path list.
Linux: 4 synthetic gate tests, 3 actual local WDL/DTZ pairs (KQvK, KNvK,
KQvKN), legal root hit, restricted root bypass, disabled exact trace.
Real N4 bench 8: 363165 nodes, all eight trace rows identical. Windows and
owner's 35-pair directory not available here. Test with tools/test_n4_syzygy.py.
PR #32 overlay stays inactive until actual endgame tests and release checks.
When using #27 direct PGO build add src/syzygy.cpp and matching compile/link
options; its original source list predates this port.
