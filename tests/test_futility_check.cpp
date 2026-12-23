// Regression FUTILITY-CHECK-001: futility pruning must never prune a checking move. Back-rank mate d1d8# is quiet, the static evaluation of the
// position (black is a queen up) is far below alpha, and the TT move d1c1 (depth 0, ordering only) is tried first, so the mate is move index 1 of a
// non-PV node at depth 1: with an unprotected futility rule it is pruned and the node does not see the mate (VALUE_MATE - 2 expected).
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

static int node_score(int futility) {
  Position p;
  if (!p.set_fen("6k1/5ppp/r7/8/8/1q6/5PPP/3R2K1 w - - 1 2")) return 12345;
  Search s;
  s.params.futility = futility;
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
  s.tt.store(p.key(), std::uint8_t(p.halfmove), ttm, -50, 0, BOUND_LOWER);
  return s.negamax(1, 0, 1, 1);
}

int main() {
  check(node_score(0) == VALUE_MATE - 2, "baseline finds d1d8# (score " + std::to_string(node_score(0)) + ")");
  check(node_score(1) == VALUE_MATE - 2, "Futility=1 still finds d1d8# (score " + std::to_string(node_score(1)) + ")");
  std::cout << (fails ? "FAILED\n" : "all passed\n");
  return fails ? 1 : 0;
}
