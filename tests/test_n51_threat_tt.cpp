#include <stdexcept>
#include <iostream>
#include <memory>
#include <sstream>
#define private public
#include "search.hpp"
#include "see.hpp"
#undef private

using namespace bt;

static int checks = 0;
static void check(bool result, const char* message) {
  ++checks;
  if (!result) throw std::runtime_error(message);
}
static void setup(Search& s, const char* fen) {
  s.clear();
  check(s.pos_.set_fen(fen), "invalid test FEN");
  s.apply_params();
  s.ev_.reset(s.pos_);
  s.keys_ = {s.pos_.key()};
  s.limits_.infinite = true;
  s.prepare_clock(false);
  s.start_tp_ = std::chrono::steady_clock::now();
  s.stop = false;
}
static void put(Search& s, Move m, int score, int depth, Bound bound, int ply = 1) {
  s.tt.store(s.pos_.key(), std::uint8_t(s.pos_.halfmove), m,
             score_to_tt(score, ply), depth, bound);
}
int main() {
  try {
    auto owner = std::make_unique<Search>(1);
    auto& s = *owner;
    constexpr const char* fen = "r6k/8/8/8/8/8/Q7/6K1 b - - 0 1";
    setup(s, fen);
    check(s.params.threat_tt_validate == 0, "experimental default");
    const Move capture = parse_uci_move(s.pos_, "a8a2");
    check(capture != Move(), "legal capture");
    auto hint = [&](Move m, int score, int depth, Bound b) {
      s.tt.clear();
      put(s, m, score, depth, b);
      return s.validated_tt_threat(3, 50, 1);
    };
    check(hint(capture, 100, 3, BOUND_LOWER) == capture, "lower cutoff");
    check(hint(capture, 50, 3, BOUND_EXACT) == capture, "exact threshold");
    check(hint(capture, 49, 3, BOUND_LOWER) == Move(), "stale window");
    check(hint(capture, 100, 3, BOUND_UPPER) == Move(), "upper bound");
    check(hint(capture, 100, 2, BOUND_LOWER) == Move(), "shallow bound");
    check(hint(Move(), 100, 3, BOUND_LOWER) == Move(), "empty move");
    check(hint(Move(56, 8, QUIET), 100, 3, BOUND_LOWER) == Move(), "wrong move flag");
    hint(capture, 100, 3, BOUND_LOWER);
    put(s, Move(), 49, 4, BOUND_LOWER);
    check(s.validated_tt_threat(3, 50, 1) == Move(), "retained move below window");
    setup(s, "r6k/8/8/p7/8/8/Q7/6K1 b - - 0 1");
    put(s, capture, 100, 3, BOUND_LOWER);
    check(s.validated_tt_threat(3, 50, 1) == Move(), "blocked rook");
    setup(s, "4k3/4r2Q/8/8/8/8/8/K3R3 b - - 0 1");
    put(s, Move(52, 55, CAPTURE), 100, 3, BOUND_LOWER);
    check(s.validated_tt_threat(3, 50, 1) == Move(), "pinned rook");
    std::cout << checks << " N5 threat TT checks passed\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "FAIL check " << checks << ": " << e.what() << '\n';
    return 1;
  }
}
