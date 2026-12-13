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
