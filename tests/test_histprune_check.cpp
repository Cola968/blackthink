// Regression HISTPRUNE-CHECK-001: history pruning must be able to spare checking moves. Same position as FUTILITY-CHECK-001: the back-rank mate
// d1d8# is quiet and move index >= 1 of a non-PV node at depth 1. With a very negative history HistPrune=1 skips it; HistPruneSafe=1 keeps it.
// standard headers first: GCC 13 rejects redefining access inside libstdc++
#include <chrono>
#include <sstream>
#include <string>
#include <vector>
#include <memory>
#include <atomic>
#define private public
#include "search.hpp"
#undef private
#include <iostream>
using namespace bt;

static int fails = 0;
static void check(bool ok, const std::string& what) { std::cout << (ok ? "ok   " : "FAIL ") << what << "\n"; if (!ok) ++fails; }

static int node_score(int hist_prune, int safe) {
  Position p;
  if (!p.set_fen("6k1/5ppp/r7/8/8/1q6/5PPP/3R2K1 w - - 1 2")) return 12345;
  Search s;
  s.params.futility = 0;
  s.params.hist_prune = hist_prune;
  s.params.hist_prune_safe = safe;
  s.apply_params();
  s.pos_ = p;
  s.ev_.reset(p);
  Limits lim;
  lim.depth = 1;
  lim.infinite = true;
  s.limits_ = lim;
  s.prepare_clock(false);
  s.start_tp_ = std::chrono::steady_clock::now();
  s.keys_.assign(2, p.key() ^ 0x9E3779B97F4A7C15ULL);  // a parent entry so that ply 1 has a path
  s.keys_[1] = p.key();
  s.root_index_ = 0;
  s.nodes_ = 0;
  Move ttm;  // d1c1
  {
    MoveList l;
    generate_legal(p, l);
    for (Move m : l) if (m.str() == "d1c1") ttm = m;
  }
  check(!(ttm == Move()), "TT move d1c1 is legal");
  s.history_[WHITE][3][59] = -12000;  // d1d8, far below -margin * depth
  s.tt.store(p.key(), std::uint8_t(p.halfmove), ttm, -50, 0, BOUND_LOWER);
  return s.negamax(1, 0, 1, 1);
}

int main() {
  const int off = node_score(0, 0), unsafe = node_score(1, 0), safe = node_score(1, 1);
  check(off == VALUE_MATE - 2, "HistPrune=0 finds d1d8# (score " + std::to_string(off) + ")");
  check(unsafe != VALUE_MATE - 2, "HistPrune=1 without the guard misses d1d8# (score " + std::to_string(unsafe) + ")");
  check(safe == VALUE_MATE - 2, "HistPrune=1 HistPruneSafe=1 finds d1d8# (score " + std::to_string(safe) + ")");
  std::cout << (fails ? "FAILED\n" : "all passed\n");
  return fails ? 1 : 0;
}
