#include "evaluator.hpp"
#include <atomic>
#include <cstring>
#include "position.hpp"

namespace bt {
namespace {
std::atomic<bool> g_verify{false};
std::atomic<long> g_mismatches{0};
}  // namespace
void Evaluator::set_verify(bool on) { g_verify = on; if (on) g_mismatches = 0; }
long Evaluator::verify_mismatches() { return g_mismatches; }

void Evaluator::set_network(std::shared_ptr<const nnue::Network> net) {
  net_ = std::move(net);
  top_ = 0;
  if (net_) {
    hidden_ = net_->hidden;
    stack_ = nnue::aligned_array<std::int16_t>(std::size_t(STACK_SIZE) * 2 * hidden_);
  } else {
    hidden_ = 0;
    stack_.reset();
  }
}

void Evaluator::reset(const Position& root) {
  top_ = 0;
  if (!net_) return;
  int f[64];
  for (int persp = 0; persp < 2; ++persp) {
    int n = nnue::active_features(root, persp, f);
    nnue::refresh(*net_, acc_ptr(0, persp), f, n);
  }
}

void Evaluator::push(const Position& before, Move m) {
  if (!net_) return;
  const int from = m.from(), to = m.to(), fl = m.flags();
  const int p = before.piece_on(from);
  const Color us = color_of(p);
  // Pieces removed from / added to the board by this move (piece, square).
  int sub_p[2], sub_s[2], add_p[2], add_s[2], ns = 0, na = 0;
  sub_p[ns] = p; sub_s[ns++] = from;
  if (fl == EP_CAPTURE) {
    sub_p[ns] = make_piece(~us, PAWN); sub_s[ns++] = to + (us == WHITE ? -8 : 8);
  } else if (m.is_capture()) {
    sub_p[ns] = before.piece_on(to); sub_s[ns++] = to;
  }
  add_p[na] = m.is_promo() ? make_piece(us, m.promo_type()) : p; add_s[na++] = to;
  if (fl == KING_CASTLE) {
    sub_p[ns] = make_piece(us, ROOK); sub_s[ns++] = to + 1;
    add_p[na] = make_piece(us, ROOK); add_s[na++] = to - 1;
  } else if (fl == QUEEN_CASTLE) {
    sub_p[ns] = make_piece(us, ROOK); sub_s[ns++] = to - 2;
    add_p[na] = make_piece(us, ROOK); add_s[na++] = to + 1;
  }
  for (int persp = 0; persp < 2; ++persp) {
    nnue::FeatureDelta d;
    d.n_sub = ns; d.n_add = na;
    for (int k = 0; k < ns; ++k) d.sub[k] = nnue::feature_index(persp, sub_p[k], sub_s[k]);
    for (int k = 0; k < na; ++k) d.add[k] = nnue::feature_index(persp, add_p[k], add_s[k]);
    nnue::update(*net_, acc_ptr(top_ + 1, persp), acc_ptr(top_, persp), d);
  }
  ++top_;
}

void Evaluator::push_null() {
  if (!net_) return;
  for (int persp = 0; persp < 2; ++persp)
    std::memcpy(acc_ptr(top_ + 1, persp), acc_ptr(top_, persp), std::size_t(hidden_) * sizeof(std::int16_t));
  ++top_;
}

void Evaluator::pop() {
  if (net_) --top_;
}

int Evaluator::evaluate(const Position& pos) const {
  if (!net_) return bt::evaluate(pos);
  if (g_verify.load(std::memory_order_relaxed) && !top_matches_refresh(pos)) ++g_mismatches;
  const int stm = pos.side;
  const int v = nnue::evaluate(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), nnue::output_bucket(pos));
  // |nnue| <= EVAL_LIMIT (20000) and |classical| < 5000, far below the mate bound (31872): the sum can never look like a mate score.
  return hybrid_ ? v + bt::evaluate(pos) : v;
}

bool Evaluator::top_matches_refresh(const Position& pos) const {
  if (!net_) return true;
  std::vector<std::int16_t> ref(hidden_);
  int f[64];
  for (int persp = 0; persp < 2; ++persp) {
    int n = nnue::active_features(pos, persp, f);
    nnue::refresh_scalar(*net_, ref.data(), f, n);  // independent scalar reference
    if (std::memcmp(ref.data(), acc_ptr(top_, persp), std::size_t(hidden_) * sizeof(std::int16_t)) != 0) return false;
  }
  return true;
}
}  // namespace bt

