#include "evaluator.hpp"
#include <atomic>
#include <cstring>
#include "position.hpp"

namespace bt {
namespace {
std::atomic<bool> g_verify{false};
std::atomic<long> g_mismatches{0};
std::atomic<bool> g_finny{true};
}  // namespace
void Evaluator::set_finny(bool on) { g_finny = on; }
void Evaluator::set_verify(bool on) { g_verify = on; if (on) g_mismatches = 0; }
long Evaluator::verify_mismatches() { return g_mismatches; }

void Evaluator::set_network(std::shared_ptr<const nnue::Network> net) {
  net_ = std::move(net);
  top_ = 0;
  if (net_) {
    hidden_ = net_->hidden;
    stack_ = nnue::aligned_array<std::int16_t>(std::size_t(STACK_SIZE) * 2 * hidden_);
    finny_acc_ = nnue::aligned_array<std::int16_t>(std::size_t(2) * FINNY_SLOTS * hidden_);
    std::memset(finny_valid_, 0, sizeof(finny_valid_));
    refreshes_ = finny_hits_ = 0;
  } else {
    hidden_ = 0;
    stack_.reset();
  }
}

void Evaluator::finny_refresh(int persp, const U64* bb, int ksq, std::int16_t* dst) {
  const nnue::KingState ks = nnue::king_state(persp, ksq);
  const int slot = ks.slot();
  std::int16_t* acc = finny_acc_.get() + (std::size_t(persp) * FINNY_SLOTS + slot) * hidden_;
  U64* cached = finny_bb_[persp][slot];
  ++refreshes_;
  if (!g_finny.load(std::memory_order_relaxed)) finny_valid_[persp][slot] = false;
  if (!finny_valid_[persp][slot]) {
    std::memcpy(acc, net_->l0b.get(), std::size_t(hidden_) * sizeof(std::int16_t));
    std::memset(cached, 0, 12 * sizeof(U64));
    finny_valid_[persp][slot] = true;
  } else {
    ++finny_hits_;
  }
  int add[64], sub[64], na = 0, ns = 0;
  for (int pc = 0; pc < 12; ++pc) {
    U64 a = bb[pc] & ~cached[pc], r = cached[pc] & ~bb[pc];
    while (a) { add[na++] = nnue::feature_index_kb(persp, pc, __builtin_ctzll(a), ks); a &= a - 1; }
    while (r) { sub[ns++] = nnue::feature_index_kb(persp, pc, __builtin_ctzll(r), ks); r &= r - 1; }
    cached[pc] = bb[pc];
  }
  nnue::add_rows(*net_, acc, add, na, false);
  nnue::add_rows(*net_, acc, sub, ns, true);
  std::memcpy(dst, acc, std::size_t(hidden_) * sizeof(std::int16_t));
}

const std::int16_t* Evaluator::materialize(int idx, int persp) const {
  const int real = frames_[idx].source[persp];
  auto& frame = frames_[real];
  if (!frame.ready[persp]) {
    const auto* parent = materialize(real - 1, persp);
    nnue::update(*net_, acc_ptr(real, persp), parent, frame.delta[persp]);
    frame.ready[persp] = true;
  }
  return acc_ptr(real, persp);
}

void Evaluator::reset(const Position& root) {
  top_ = 0;
  if (!net_) return;
  frames_[0].source[0] = frames_[0].source[1] = 0;
  frames_[0].ready[0] = frames_[0].ready[1] = true;
  frames_[0].eval_ready[0] = frames_[0].eval_ready[1] = false;
  if (net_->king_buckets()) {
    U64 bb[12];
    for (int c = 0; c < 2; ++c)
      for (int t = 0; t < 6; ++t) bb[make_piece(Color(c), PieceType(t))] = root.pieces(Color(c), PieceType(t));
    for (int persp = 0; persp < 2; ++persp) finny_refresh(persp, bb, root.king_sq(Color(persp)), acc_ptr(0, persp));
    return;
  }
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
  auto& frame = frames_[top_ + 1];
  frame.source[0] = frame.source[1] = top_ + 1;
  frame.ready[0] = frame.ready[1] = false;
  frame.eval_ready[0] = frame.eval_ready[1] = false;
  if (net_->king_buckets()) {
    for (int persp = 0; persp < 2; ++persp) {
      const int kb = before.king_sq(Color(persp));
      const bool king_moved = p == make_piece(Color(persp), KING);
      const int ka = king_moved ? to : kb;
      const nnue::KingState ks_new = nnue::king_state(persp, ka);
      // Build the post-move board only for the rare changed king bucket,
      // not for every move. At most one perspective changes its king.
      if (king_moved && nnue::king_state(persp,kb).slot() != ks_new.slot()) {
        U64 bb[12];
        for (int c = 0; c < 2; ++c)
          for (int t = 0; t < 6; ++t) bb[make_piece(Color(c), PieceType(t))] = before.pieces(Color(c), PieceType(t));
        for (int k = 0; k < ns; ++k) bb[sub_p[k]] ^= 1ULL << sub_s[k];
        for (int k = 0; k < na; ++k) bb[add_p[k]] ^= 1ULL << add_s[k];
        finny_refresh(persp, bb, ka, acc_ptr(top_ + 1, persp));
        frame.ready[persp] = true;
        continue;
      }
      auto& d = frame.delta[persp];
      d.n_sub = ns; d.n_add = na;
      for (int k = 0; k < ns; ++k) d.sub[k] = nnue::feature_index_kb(persp, sub_p[k], sub_s[k], ks_new);
      for (int k = 0; k < na; ++k) d.add[k] = nnue::feature_index_kb(persp, add_p[k], add_s[k], ks_new);
    }
    ++top_;
    return;
  }
  for (int persp = 0; persp < 2; ++persp) {
    auto& d = frame.delta[persp];
    d.n_sub = ns; d.n_add = na;
    for (int k = 0; k < ns; ++k) d.sub[k] = nnue::feature_index(persp, sub_p[k], sub_s[k]);
    for (int k = 0; k < na; ++k) d.add[k] = nnue::feature_index(persp, add_p[k], add_s[k]);
  }
  ++top_;
}

void Evaluator::push_null() {
  if (!net_) return;
  // Board features do not change. Both perspectives alias the same previous
  // real slots (even if still pending); no accumulator memcpy is necessary.
  frames_[top_ + 1].source[0] = frames_[top_].source[0];
  frames_[top_ + 1].source[1] = frames_[top_].source[1];
  ++top_;
}

void Evaluator::pop() {
  if (net_) --top_;
}

int Evaluator::evaluate(const Position& pos) const {
  if (!net_) return bt::evaluate(pos);
  if (g_verify.load(std::memory_order_relaxed) && !top_matches_refresh(pos)) ++g_mismatches;
  const int stm = pos.side;
  // The board and material bucket are unchanged by null moves. Cache one
  // raw NNUE score per real stack slot and side; PVS/LMR re-searches can
  // revisit a slot. Real pushes and reset invalidate both sides. Hybrid
  // classical score is deliberately computed separately.
  auto& real = frames_[frames_[top_].source[0]];
  if (!real.eval_ready[stm]) {
    real.raw_eval[stm] = nnue::evaluate(*net_, materialize(top_, stm), materialize(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme));
    real.eval_ready[stm] = true;
  }
  const int v = real.raw_eval[stm];
  // |nnue| <= EVAL_LIMIT (20000) and |classical| < 5000, far below the mate bound (31872): the sum can never look like a mate score.
  return hybrid_ ? v + bt::evaluate(pos) : v;
}

bool Evaluator::top_matches_refresh(const Position& pos) const {
  if (!net_) return true;
  std::vector<std::int16_t> ref(hidden_);
  int f[64];
  for (int persp = 0; persp < 2; ++persp) {
    int n = nnue::active_features(pos, persp, f, net_->king_buckets());
    nnue::refresh_scalar(*net_, ref.data(), f, n);  // independent scalar reference
    if (std::memcmp(ref.data(), materialize(top_, persp), std::size_t(hidden_) * sizeof(std::int16_t)) != 0) return false;
  }
  return true;
}
}  // namespace bt
