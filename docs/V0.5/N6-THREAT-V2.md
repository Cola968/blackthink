# N6 Threat Awareness 2.0 — TH04 and TH05
Base: 4e362dbc7bc46daf894ace680e2f42e33888a8b1 (Claude night branch).
Independent experimental branch; no N5.1 integration, release, or Elo claim.

Both new UCI spin switches default to 0 and require at least one of
ThreatOrdering / ThreatLMR / ThreatFutility to be enabled.

- TH04 `ThreatTTValidate=1`: validate the failed-null-move TT hint against
  the child window, normalized ply-relative score, bound, depth, ordinary
  capture geometry, king legality and SEE >= 1. Reject missing moves.
- TH05 `ThreatLiveCutoff=1`: return explicit cutoff provenance from
  negamax/qsearch. A searched cutoff move is preferred and must pass the
  same capture check. A TT cutoff can use only its actual TT snapshot;
  stand-pat, reverse futility and other non-move returns produce no threat.
  TH05 incorporates TH04 validation on its fallback, even when TH04 is off.
  TT hints are not a proof of a forced threat: a retained move may still
  originate from an older search. The live path is preferable.
- Each Search instance owns its evidence on the call stack; helpers do not
  share evidence. Existing TT layout and replacement policy are unchanged.
- En passant, promotions, quiet checks, mate scores, threat severity and
  additional countermeasure heuristics are not expanded in this patch.
  No board copy / complete move generation added to ordinary move ordering.

## Local validation (isolated Linux scratch, not the owner's Windows PC)
C++20, GCC 14, -O2 -pthread; classical evaluator, 1 thread:
- test_threat_v2: 24 checks passed (includes fixture checks).
- test_perft, test_search, test_uci, test_futility_check: passed.
  The existing futility test required including sstream before its private
  access macro; that test-only build portability fix is included.
- Default-off bench: depth 5 = 34,018 nodes; depth 8 = 303,458 nodes,
  identical to the base for all eight positions, moves and scores.
- UCI options registered; bench 8 with ThreatOrdering and either new switch
  completed (296,339 nodes in each arm). This is a smoke test, not Elo evidence.

## Next experimental gates (after current N5.1 runs)
Use the accepted N5.1 engine/net and same compiler flags. Hold the underlying
threat feature(s) fixed; compare TH04 vs original, then TH05 vs TH04 if TH04
wins (TH05 can also be compared directly to original if TH04 is rejected).
Use linked CTest target threat_v2, existing Rule-50/TT/SEE/NNUE gates,
independent blunder suite, and paired time-SPRT. Record NPS, forfeits,
sample size and uncertainty. No automatic release or live deployment.

## Follow-up — TH06–TH09 and cache
All four additional switches default to zero:
- TH06 `ThreatSafeEscape`: reject immediately SEE-losing escape/block
  moves for protection (they remain normal legal search candidates).
- TH07 `ThreatDefenderSEE`: consider extra defenders even when the target
  already has a defender. Cheap geometry and SEE shortlist first, then
  verify the specific original capture after a temporary board transition.
  No full legal move generation or board copy for unrelated moves.
- TH08 `ThreatSeverityLMR`: with ThreatLiveCutoff and ThreatLMR, a live
  capture with SEE >= 250 cp may reduce LMR by two plies, otherwise one.
  Always keep at least one ply of existing reduction; never extend.
- TH09 `ThreatSEE`: only with TH04 or TH05, relax quiet SEE-pruning by
  40 cp for a detected countermeasure. Ordinary quiets and captures retain
  their original thresholds. This can operate without other threat protections.
- Cache the countermeasure decision when both ordering and protection
  require it; selection sort permutes the cache with the moves.
- Preserve parent threat squares around same-ply NMP verification when
  TH04/TH05 is active; a different search window must not leak its hint.

TH06 and TH07 change a heuristic, not the rules of chess. Standard SEE ignores
some pins and does not prove safety against other tactical continuations.
TH08 and TH09 likewise remain experiments; no historical-position exceptions.

### Follow-up validation
Isolated Linux, same compiler and flags as above. 51 threat tests pass,
including a full negamax failed-null-move / qsearch / live capture propagation
and board restoration. Existing Perft, Search, Futility and UCI tests pass.
Default-off and all three previous threat-mode bench configurations
(legacy, TH04, TH05; ordering+LMR+futility on) match the previous commit's
depth-8 moves, scores and nodes exactly. A 4-thread UCI search with the new
options active completed.

Classical bench depth 8, TH05 + ordering + LMR, 1 thread:
| Arm | Nodes |
| --- | ---: |
| Baseline | 283222 |
| TH06 | 283163 |
| TH07 | 283299 |
| TH08 | 283222 |
| TH09 | 283232 |

These are search-tree smoke comparisons; no speed or strength conclusion.
No production NNUE or Ryzen timing claim. TH08 can have identical nodes
on this small suite even when its dedicated unit fixture proves activation.

### Testing order
On the confirmed N5.1/N6 baseline, test TH04 and TH05 first. Then test
TH06, TH07, TH09 separately; TH08 requires admitted TH05 + ThreatLMR.
Re-run the unchanged independent tactical/holdout suite and paired time-SPRT
before promoting each feature. Never activate all options in a release just
because the combined smoke test passes. No CPU/GPU run on the owner's PC
was started by this work.

ASan + UBSan: 51 targeted checks passed with halt_on_error=1. LeakSanitizer
could not run under the sandbox's ptrace restrictions and was disabled
for that run; no leak-test claim.
