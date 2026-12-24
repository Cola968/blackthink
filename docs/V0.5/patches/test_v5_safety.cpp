// Regression tests for the ported N4 safety fixes (public API only).
#include "search.hpp"
#include <iostream>
using namespace bt;
static int failures = 0;
static void check(bool ok, const std::string& name) { std::cout << (ok ? "PASS " : "FAIL ") << name << '\n'; failures += !ok; }
int main() {
  // 1. Same board, different halfmove clock: a cached low-clock forced mate must not be replayed at halfmove 99.
  Position low, high, child;
  low.set_fen("k7/3Q4/2K5/8/8/8/8/8 b - - 0 1");
  high.set_fen("k7/4Q3/2K5/8/8/8/8/8 w - - 98 1");
  Move forced = parse_uci_move(high, "e7d7");
  child = high; Undo u; child.make(forced, u);
  check(child.key() == low.key() && child.halfmove == 99, "same board, different clock");
  Search warm, cold;
  Limits l; l.depth = 4;
  auto m = warm.run(low, {}, l);
  check(m.score <= -VALUE_MATE_BOUND, "warm: low-clock position is a forced mate for black");
  l.depth = 1; l.searchmoves = {forced};
  auto a = warm.run(high, {}, l), b = cold.run(high, {}, l);
  check(a.score == b.score && b.score == 0, "no stale TT mate at halfmove 99 (warm " + format_score(a.score) + ", cold " + format_score(b.score) + ")");
  // 2. Quiet mate on the 100th halfmove is still a mate.
  Position q; q.set_fen("k7/3Q4/2K5/8/8/8/8/8 w - - 99 1");
  Search sq; Limits lq; lq.depth = 2;
  auto r = sq.run(q, {}, lq);
  check(r.score >= VALUE_MATE_BOUND, "quiet mate at halfmove 99 retained (" + format_score(r.score) + ")");
  // 3. A checkmated root is not scored like stalemate.
  Position mated, stale;
  mated.set_fen("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1");
  stale.set_fen("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1");
  Search s1, s2; Limits l1; l1.depth = 1;
  check(s1.run(mated, {}, l1).score == -VALUE_MATE, "checkmated root scores -VALUE_MATE");
  check(s2.run(stale, {}, l1).score == 0, "stalemated root scores 0");
  std::cout << (failures ? "FAILED\n" : "all passed\n");
  return failures ? 1 : 0;
}
