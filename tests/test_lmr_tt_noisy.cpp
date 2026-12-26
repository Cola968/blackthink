// Regression test for the LmrTTNoisy option (off by default).
#include "search.hpp"
#include <iostream>
#include <string>
using namespace bt;

namespace bt {
struct SearchTestAccess {
  struct Result { std::uint64_t nodes, deepened; int score; };
  // One negamax call at ply 0 with a hash move planted for the root (stored too shallow to cut).
  static Result trial(const char* fen, const char* hash_move, int enable) {
    Position p;
    if (!p.set_fen(fen)) throw std::string("bad FEN");
    const Move mv = parse_uci_move(p, hash_move);
    if (mv == Move()) throw std::string("bad move ") + hash_move;
    Search s(1);
    s.pos_ = p;
    s.ev_.reset(p);
    s.keys_ = {p.key()};
    s.root_index_ = 0;
    s.limits_.infinite = true;
    s.prepare_clock(false);
    s.params.lmr_tt_noisy = enable;
    s.tt.store(p.key(), std::uint8_t(p.halfmove), mv, 0, 1, BOUND_UPPER);
    const int score = s.negamax(4, -VALUE_INF, VALUE_INF, 0, -1);
    return {s.nodes_, s.tt_noisy_reductions_, score};
  }
};
}  // namespace bt

int main() {
  int failures = 0;
  auto check = [&](bool ok, const char* label) {
    std::cout << (ok ? "PASS " : "FAIL ") << label << "\n";
    failures += !ok;
  };
  check(SearchParams{}.lmr_tt_noisy == 0, "off by default");
  // White can capture on d5 (Nc3xd5 is in the list) and has many quiet moves.
  const char* fen = "r1bqkbnr/ppp2ppp/2n5/3pp3/4P3/2N2N2/PPPP1PPP/R1BQKB1R w KQkq - 0 4";
  const auto off = SearchTestAccess::trial(fen, "c3d5", 0);
  const auto on = SearchTestAccess::trial(fen, "c3d5", 1);
  const auto again = SearchTestAccess::trial(fen, "c3d5", 1);
  check(off.deepened == 0, "off: no reduction is deepened");
  check(on.deepened > 0, "on: quiet moves behind a capture hash move are reduced further");
  check(on.nodes != off.nodes, "on: the searched tree differs");
  check(on.nodes == again.nodes && on.score == again.score && on.deepened == again.deepened, "on: deterministic");
  // Start position: no capture exists within reach of a depth-4 search's reducing nodes.
  const char* start = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
  const auto q_off = SearchTestAccess::trial(start, "e2e4", 0);
  const auto q_on = SearchTestAccess::trial(start, "e2e4", 1);
  check(q_on.deepened == 0 && q_on.nodes == q_off.nodes && q_on.score == q_off.score, "quiet hash move: identical tree");
  return failures ? 1 : 0;
}
