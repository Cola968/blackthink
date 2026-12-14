#include "evaluator.hpp"
#include <atomic>
#include <cstring>
#include "position.hpp"

namespace bt {
namespace {
std::atomic<bool> g_verify{false};
std::atomic<long> g_mismatches{0};
std::atomic<bool> g_finny{true};
std::atomic<bool> g_lazy{false};
}  // namespace
void Evaluator::set_finny(bool on) { g_finny = on; }
void Evaluator::set_lazy(bool on) { g_lazy = on; }
bool Evaluator::lazy() { return g_lazy.load(std::memory_order_relaxed); }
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
    refreshes_ = finny_hits_ = applied_ = evals_ = 0;
    pushes_ = 0;
  } else {
    hidden_ = 0;
    stack_.reset();
  }
}

void Evaluator::finny_refresh(int persp, const U64* bb, int ksq, std::int16_t* dst) const {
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

void Evaluator::reset(const Position& root) {
  top_ = 0;
  if (!net_) return;
  valid_[0] = true;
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

// Records the transition (top_ -> idx = top_+1) of move m: feature deltas per perspective, or a king-bucket refresh request with the after-move
// piece bitboards. Pure function of (before, m); identical for eager and lazy mode.
void Evaluator::build_pending(const Position& before, Move m, int idx) {
  Pending& pd = pending_[idx];
  pd.null_move = false; pd.refresh[0] = pd.refresh[1] = false;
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
  const bool kb = net_->king_buckets();
  bool bb_built = false;
  for (int persp = 0; persp < 2; ++persp) {
    nnue::KingState ks_new;
    if (kb) {
      const int kbsq = before.king_sq(Color(persp));
      const bool king_moved = p == make_piece(Color(persp), KING);
      const int ka = king_moved ? to : kbsq;
      const nnue::KingState ks_old = nnue::king_state(persp, kbsq);
      ks_new = nnue::king_state(persp, ka);
      if (king_moved && ks_old.slot() != ks_new.slot()) {
        if (!bb_built) {  // only a king-bucket change needs the full after-move bitboards
          U64* bb = pending_bb_[idx];
          for (int c = 0; c < 2; ++c)
            for (int t = 0; t < 6; ++t) bb[make_piece(Color(c), PieceType(t))] = before.pieces(Color(c), PieceType(t));
          for (int k = 0; k < ns; ++k) bb[sub_p[k]] ^= 1ULL << sub_s[k];
          for (int k = 0; k < na; ++k) bb[add_p[k]] ^= 1ULL << add_s[k];
          bb_built = true;
        }
        pd.refresh[persp] = true; pd.ksq[persp] = ka;
        continue;
      }
    }
    nnue::FeatureDelta& d = pd.d[persp];
    d.n_sub = ns; d.n_add = na;
    for (int k = 0; k < ns; ++k) d.sub[k] = kb ? nnue::feature_index_kb(persp, sub_p[k], sub_s[k], ks_new) : nnue::feature_index(persp, sub_p[k], sub_s[k]);
    for (int k = 0; k < na; ++k) d.add[k] = kb ? nnue::feature_index_kb(persp, add_p[k], add_s[k], ks_new) : nnue::feature_index(persp, add_p[k], add_s[k]);
  }
}

void Evaluator::apply_pending(int idx) const {
  const Pending& pd = pending_[idx];
  ++applied_;
  for (int persp = 0; persp < 2; ++persp) {
    if (pd.null_move) std::memcpy(acc_ptr(idx, persp), acc_ptr(idx - 1, persp), std::size_t(hidden_) * sizeof(std::int16_t));
    else if (pd.refresh[persp]) finny_refresh(persp, pending_bb_[idx], pd.ksq[persp], acc_ptr(idx, persp));
    else nnue::update(*net_, acc_ptr(idx, persp), acc_ptr(idx - 1, persp), pd.d[persp]);
  }
}

void Evaluator::materialize() const {
  if (!net_ || valid_[top_]) return;
  int j = top_;
  while (!valid_[j]) --j;  // valid_[0] is set by reset()
  for (int k = j + 1; k <= top_; ++k) { apply_pending(k); valid_[k] = true; }
}

void Evaluator::push(const Position& before, Move m) {
  if (!net_) return;
  ++pushes_;
  build_pending(before, m, top_ + 1);
  ++top_;
  if (g_lazy.load(std::memory_order_relaxed)) { valid_[top_] = false; return; }
  apply_pending(top_);
  valid_[top_] = true;
}

void Evaluator::push_null() {
  if (!net_) return;
  ++pushes_;
  pending_[top_ + 1].null_move = true;
  ++top_;
  if (g_lazy.load(std::memory_order_relaxed)) { valid_[top_] = false; return; }
  apply_pending(top_);
  valid_[top_] = true;
}

void Evaluator::pop() {
  if (net_) --top_;
}

int Evaluator::evaluate(const Position& pos) const {
  if (!net_) return bt::evaluate(pos);
  ++evals_;
  materialize();
  if (g_verify.load(std::memory_order_relaxed) && !top_matches_refresh(pos)) ++g_mismatches;
  const int stm = pos.side;
  const int v = nnue::evaluate(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme));
  // |nnue| <= EVAL_LIMIT (20000) and |classical| < 5000, far below the mate bound (31872): the sum can never look like a mate score.
  return hybrid_ ? v + bt::evaluate(pos) : v;
}

bool Evaluator::top_matches_refresh(const Position& pos) const {
  if (!net_) return true;
  materialize();
  std::vector<std::int16_t> ref(hidden_);
  int f[64];
  for (int persp = 0; persp < 2; ++persp) {
    int n = nnue::active_features(pos, persp, f, net_->king_buckets());
    nnue::refresh_scalar(*net_, ref.data(), f, n);  // independent scalar reference
    if (std::memcmp(ref.data(), acc_ptr(top_, persp), std::size_t(hidden_) * sizeof(std::int16_t)) != 0) return false;
  }
  return true;
}
}  // namespace bt
