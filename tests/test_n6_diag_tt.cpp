#include <iostream>
#include "evaluator.hpp"
#include "movegen.hpp"
#include "tt.hpp"
#define private public
#include "search.hpp"
#undef private
using namespace bt;

int main() {
  auto run = [](bool seed, bool disable) {
    Search s(1);
    s.pos_.set_fen(Position::START_FEN);
    s.keys_.push_back(s.pos_.key());
    s.ev_.reset(s.pos_);
    s.params.diag_no_ttcut = disable;
    if (seed)
      s.tt.store(s.pos_.key(), std::uint8_t(s.pos_.halfmove), Move(), 1234, 0, BOUND_EXACT);
    return s.qsearch(-VALUE_INF, VALUE_INF, 0);
  };
  const int clean = run(false, true);
  const int enabled = run(true, false);
  const int bypassed = run(true, true);
  std::cout << "No cache: " << clean << "\nTT enabled: " << enabled
            << "\nDiagNoTTCut=1: " << bypassed << "\n";
  return (clean != 1234 && enabled == 1234 && bypassed == clean) ? 0 : 1;
}
