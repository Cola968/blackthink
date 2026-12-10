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
  dirty_[0] = {};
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

// BT-A3: rows of the pawn-structure features (all of them, or the difference between two pawn configurations) added to / subtracted from an accumulator.
static void add_pawn_set(const nnue::Network& net, std::int16_t* acc, const std::array<std::uint64_t, 5>& s, bool subtract) {
  int f[64], n = 0;
  for (int w = 0; w < 5; ++w)
    for (U64 b = s[w]; b; b &= b - 1) f[n++] = nnue::NUM_FEATURES_KB + w * 64 + __builtin_ctzll(b);
  nnue::add_rows(net, acc, f, n, subtract);
}

void Evaluator::reset(const Position& root) {
  top_ = 0;
  if (!net_) return;
  dirty_[0] = {};
  dirty_[0].valid = 3;
  for (int c = 0; c < 2; ++c) dirty_[0].pawns[c] = root.pieces(Color(c), PAWN);
  for (int p = 0; p < 2; ++p) dirty_[0].king[p] = root.king_sq(Color(p));
  if (net_->king_buckets()) {
    U64 bb[12];
    for (int c = 0; c < 2; ++c)
      for (int t = 0; t < 6; ++t) bb[make_piece(Color(c), PieceType(t))] = root.pieces(Color(c), PieceType(t));
    for (int persp = 0; persp < 2; ++persp) {
      finny_refresh(persp, bb, root.king_sq(Color(persp)), acc_ptr(0, persp));
      if (net_->pawn_features()) add_pawn_set(*net_, acc_ptr(0, persp), nnue::pawn_feature_set(persp, dirty_[0].pawns[0], dirty_[0].pawns[1]), false);
    }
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
  assert(top_ + 1 < STACK_SIZE);
  auto& next = dirty_[++top_];
  next = {}; // never keep validity from a previously searched sibling
  next.ns = ns;
  next.na = na;
  if (net_->pawn_features()) {
    for (int c = 0; c < 2; ++c) next.pawns[c] = before.pieces(Color(c), PAWN);
    for (int k = 0; k < ns; ++k)
      if (sub_p[k] == make_piece(color_of(sub_p[k]), PAWN)) next.pawns[color_of(sub_p[k])] &= ~(1ULL << sub_s[k]);
    for (int k = 0; k < na; ++k)
      if (add_p[k] == make_piece(color_of(add_p[k]), PAWN)) next.pawns[color_of(add_p[k])] |= 1ULL << add_s[k];
  }
  for (int k = 0; k < ns; ++k) {
    next.sub_p[k] = sub_p[k];
    next.sub_s[k] = sub_s[k];
  }
  for (int k = 0; k < na; ++k) {
    next.add_p[k] = add_p[k];
    next.add_s[k] = add_s[k];
  }
  for (int persp = 0; persp < 2; ++persp)
    next.king[persp] = p == make_piece(Color(persp), KING)
                        ? to : before.king_sq(Color(persp));
}

void Evaluator::push_null() {
  if (!net_) return;
  assert(top_ + 1 < STACK_SIZE);
  auto& next = dirty_[top_ + 1];
  next = {};
  for (int p = 0; p < 2; ++p) { next.king[p] = dirty_[top_].king[p]; next.pawns[p] = dirty_[top_].pawns[p]; }
  ++top_;
}

void Evaluator::replay_delta(int i, int persp) {
  auto& frame = dirty_[i];
  const unsigned bit = 1u << persp;
  assert(dirty_[i - 1].valid & bit);
  if (!frame.ns && !frame.na) {
    std::memcpy(acc_ptr(i, persp), acc_ptr(i - 1, persp),
                std::size_t(hidden_) * sizeof(std::int16_t));
  } else {
    nnue::FeatureDelta d;
    d.n_sub = frame.ns;
    d.n_add = frame.na;
    const auto ks = nnue::king_state(persp, frame.king[persp]);
    auto feature = [&](int pc, int sq) {
      return net_->king_buckets()
        ? nnue::feature_index_kb(persp, pc, sq, ks)
        : nnue::feature_index(persp, pc, sq);
    };
    for (int k = 0; k < frame.ns; ++k) d.sub[k] = feature(frame.sub_p[k], frame.sub_s[k]);
    for (int k = 0; k < frame.na; ++k) d.add[k] = feature(frame.add_p[k], frame.add_s[k]);
    nnue::update(*net_, acc_ptr(i, persp), acc_ptr(i - 1, persp), d);
  }
  if (net_->pawn_features()) {
    const auto& prev = dirty_[i - 1];
    if (frame.pawns[0] != prev.pawns[0] || frame.pawns[1] != prev.pawns[1]) {
      const auto old_set = nnue::pawn_feature_set(persp, prev.pawns[0], prev.pawns[1]);
      const auto new_set = nnue::pawn_feature_set(persp, frame.pawns[0], frame.pawns[1]);
      std::array<std::uint64_t, 5> rem{}, add{};
      for (int w = 0; w < 5; ++w) { rem[w] = old_set[w] & ~new_set[w]; add[w] = new_set[w] & ~old_set[w]; }
      add_pawn_set(*net_, acc_ptr(i, persp), rem, true);
      add_pawn_set(*net_, acc_ptr(i, persp), add, false);
    }
  }
  frame.valid |= bit;
}

void Evaluator::ensure_accumulator(int persp, const Position& pos) {
  const unsigned bit = 1u << persp;
  if (dirty_[top_].valid & bit) return;
  int i = top_;
  while (i > 0 && !(dirty_[i].valid & bit)) {
    if (net_->king_buckets() &&
        nnue::king_state(persp, dirty_[i].king[persp]).slot() !=
        nnue::king_state(persp, dirty_[i - 1].king[persp]).slot()) {
      // No board snapshots needed: refresh the actual current position.
      // Intermediate frames remain invalid and can be rebuilt after pop.
      U64 bb[12];
      for (int c = 0; c < 2; ++c)
        for (int t = 0; t < 6; ++t)
          bb[make_piece(Color(c), PieceType(t))] = pos.pieces(Color(c), PieceType(t));
      finny_refresh(persp, bb, pos.king_sq(Color(persp)), acc_ptr(top_, persp));
      if (net_->pawn_features()) add_pawn_set(*net_, acc_ptr(top_, persp),
          nnue::pawn_feature_set(persp, pos.pieces(WHITE, PAWN), pos.pieces(BLACK, PAWN)), false);
      dirty_[top_].valid |= bit;
      return;
    }
    --i;
  }
  assert(dirty_[i].valid & bit);
  while (i < top_) replay_delta(++i, persp);
}

void Evaluator::pop() {
  if (net_) --top_;
}

int Evaluator::evaluate(const Position& pos) {
  if (!net_) return bt::evaluate(pos);
  ensure_accumulator(0, pos);
  ensure_accumulator(1, pos);
  if (g_verify.load(std::memory_order_relaxed) && !top_matches_refresh(pos)) ++g_mismatches;
  const int stm = pos.side;
  const int v = nnue::evaluate(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme));
  // |nnue| <= EVAL_LIMIT (20000) and |classical| < 5000, far below the mate bound (31872): the sum can never look like a mate score.
  return hybrid_ ? v + bt::evaluate(pos) : v;
}

bool Evaluator::top_matches_refresh(const Position& pos) {
  if (!net_) return true;
  ensure_accumulator(0, pos);
  ensure_accumulator(1, pos);
  std::vector<std::int16_t> ref(hidden_);
  int f[128];
  for (int persp = 0; persp < 2; ++persp) {
    int n = nnue::active_features(pos, persp, f, net_->king_buckets(), net_->pawn_features());
    nnue::refresh_scalar(*net_, ref.data(), f, n);  // independent scalar reference
    if (std::memcmp(ref.data(), acc_ptr(top_, persp), std::size_t(hidden_) * sizeof(std::int16_t)) != 0) return false;
  }
  return true;
}
}  // namespace bt

