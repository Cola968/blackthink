// TT halfmove-bucket regression (suspicion V1): 0<->63 aliasing, mate score round trips, reuse near the 100-halfmove boundary.
#include <cstdio>
#include "search.hpp"
#include "tt.hpp"
using namespace bt;
static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { ++fails; std::printf("FAIL: %s\n", msg); } else std::printf("ok:   %s\n", msg); } while (0)
int main() {
  TranspositionTable tt(1); TTEntry e; const U64 k = 0x123456789abcdef1ULL; Move m;
  // bucket structure
  tt.clear(); tt.store(k, 0, m, 50, 5, BOUND_EXACT); CHECK(tt.probe(k, 63, e), "stored at halfmove 0 is returned at halfmove 63 (shared bucket)");
  tt.clear(); tt.store(k, 63, m, 50, 5, BOUND_EXACT); CHECK(tt.probe(k, 0, e), "stored at halfmove 63 is returned at halfmove 0 (shared bucket)");
  tt.clear(); tt.store(k, 63, m, 50, 5, BOUND_EXACT); CHECK(!tt.probe(k, 64, e), "63 -> 64 separated");
  tt.clear(); tt.store(k, 64, m, 50, 5, BOUND_EXACT); CHECK(!tt.probe(k, 63, e) && !tt.probe(k, 65, e) && tt.probe(k, 64, e), "64 only matches 64");
  tt.clear(); tt.store(k, 99, m, 50, 5, BOUND_EXACT); CHECK(tt.probe(k, 99, e) && !tt.probe(k, 98, e), "99 exact");
  // mate score round trip, positive and negative
  for (int ply : {0, 1, 17, 100}) for (int sgn : {1, -1}) { int s = sgn * (VALUE_MATE - 25); int st = score_to_tt(s, ply); CHECK(score_from_tt(st, ply) == s && st > -32768 && st < 32768, "mate round trip fits int16"); }
  // mate stored node-relative: found at ply 3 as "mate in 40 plies from the root" = 37 plies from the node; reused at another ply and clock
  {
    tt.clear(); tt.store(k, 0, m, score_to_tt(VALUE_MATE - 40, 3), 20, BOUND_EXACT);
    CHECK(tt.probe(k, 63, e), "long mate stored at hm0 is a hit at hm63 (the unpatched code returns it as a cutoff)");
    const int st = e.score;  // node-relative, distance from the node = 37 plies
    CHECK(VALUE_MATE - st == 37, "node-relative mate distance is 37 plies");
    CHECK(!tt_mate_usable(st, 63), "patched: 37-ply mate at halfmove 63 NOT usable (63+37=100: draw first)");
    CHECK(tt_mate_usable(st, 62), "patched: usable at halfmove 62 (62+37=99)");
    CHECK(tt_mate_usable(st, 0) && tt_mate_usable(st, 59), "patched: usable at low clocks");
    CHECK(!tt_mate_usable(-st, 63) && tt_mate_usable(-st, 62), "patched: negative (being mated) symmetric");
    CHECK(tt_mate_usable(500, 98) && tt_mate_usable(-500, 98), "non-mate scores unaffected");
    CHECK(tt_mate_usable(score_to_tt(VALUE_MATE - 5, 3), 90), "short mate (5 plies) usable at halfmove 90 (90+2<100)");
  }
  std::printf(fails ? "FAILED %d\n" : "ALL PASSED\n", fails); return fails != 0;
}
