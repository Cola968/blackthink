// Exercise both experimental histories via runtime options. The frozen defaults keep them off.
#include <sstream>
#include <memory>
#include <stdexcept>
#define private public
#include "search.hpp"
#undef private
#include <iostream>

using namespace bt;

static void setup(Search& s, const char* fen) {
  if (!s.pos_.set_fen(fen)) throw std::invalid_argument(fen);
  s.params.cont_hist = 1;
  s.params.corr_hist = 1;
  s.apply_params();
  s.ev_.reset(s.pos_);
  s.keys_ = {s.pos_.key()};
  s.limits_.infinite = true;
  s.prepare_clock(false);
  s.start_tp_ = std::chrono::steady_clock::now();
}

static bool evasion_context() {
  auto holder = std::make_unique<Search>(1);
  Search& s = *holder;
  setup(s, "6k1/8/8/8/8/8/6p1/2K3R1 w - - 0 1");
  const auto capture = parse_uci_move(s.pos_, "g1g2");
  if (capture == Move() || !s.gives_check(capture)) return false;
  s.stack_piece_[1] = NO_PIECE;
  s.qsearch(-VALUE_INF, VALUE_INF, 0);
  return s.stack_piece_[1] == s.pos_.piece_on(capture.from()) && s.stack_to_[1] == capture.to();
}

static bool correction(bool capture_best) {
  auto holder = std::make_unique<Search>(1);
  Search& s = *holder;
  setup(s, "6kr/8/8/8/8/8/1p6/1R4K1 w - - 0 1");
  auto& p = s.pos_;
  const auto preferred = parse_uci_move(p, capture_best ? "b1b2" : "b1a1");
  if (preferred == Move() || preferred.is_capture() != capture_best) return false;
  MoveList moves;
  generate_legal(p, moves);
  // A controlled fail-low below raw eval. Only the quiet best may train history.
  for (auto m : moves) {
    Undo u;
    p.make(m, u);
    s.tt.store(p.key(), std::uint8_t(p.halfmove), Move(), m == preferred ? 1200 : 1400, 4, BOUND_EXACT);
    p.unmake(m, u);
  }
  s.tt.store(p.key(), 0, preferred, 0, 0, BOUND_UPPER);
  if (s.negamax(1, 5000, 5001, 0) != -1200) return false;
  bool learned = false;
  for (auto v : s.corr_pawn_[WHITE]) learned |= v != 0;
  return learned == !capture_best;
}

int main() {
  bool q = evasion_context(), cap = correction(true), quiet = correction(false);
  std::cout << "evasion " << q << " fail-low capture " << cap << " fail-low quiet " << quiet << '\n';
  return !(q && cap && quiet);
}
