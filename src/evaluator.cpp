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
    thr_.assign(net_->num_threats ? std::size_t(STACK_SIZE) : 0, {});
    thr_acc_ = net_->num_threats ? nnue::aligned_array<std::int16_t>(std::size_t(STACK_SIZE) * 2 * std::size_t(hidden_)) : nullptr;
  } else {
    hidden_ = 0;
    stack_.reset();
  }
}

void Evaluator::finny_refresh(int persp, const U64* bb, int ksq, std::int16_t* dst) {
  const nnue::KingState ks = nnue::king_state(persp, ksq, net_->mirrored);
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

void Evaluator::reset(const Position&) {
  top_ = 0;
  if (!thr_.empty()) thr_[0].ok = false;
  change_[0] = Change{};
  change_[0].refresh[0] = change_[0].refresh[1] = true;  // computed by a refresh on the first evaluation
}

void Evaluator::push(const Position& before, Move m) {
  if (!net_) return;
  Change& c = change_[++top_];
  if (!thr_.empty()) thr_[std::size_t(top_)].ok = false;
  const int from = m.from(), to = m.to(), fl = m.flags();
  const int p = before.piece_on(from);
  const Color us = color_of(p);
  c.n_sub = c.n_add = 1;
  c.computed[0] = c.computed[1] = c.refresh[0] = c.refresh[1] = false;
  auto sub = [&](int pc, int sq) { c.sub_p[c.n_sub] = std::uint8_t(pc); c.sub_s[c.n_sub++] = std::uint8_t(sq); };
  c.sub_p[0] = std::uint8_t(p); c.sub_s[0] = std::uint8_t(from);
  c.add_p[0] = std::uint8_t(m.is_promo() ? make_piece(us, m.promo_type()) : p); c.add_s[0] = std::uint8_t(to);
  if (fl == EP_CAPTURE) sub(make_piece(~us, PAWN), to + (us == WHITE ? -8 : 8));
  else if (m.is_capture()) sub(before.piece_on(to), to);
  else if (fl == KING_CASTLE || fl == QUEEN_CASTLE) {
    const int rook = make_piece(us, ROOK);
    sub(rook, fl == KING_CASTLE ? to + 1 : to - 2);
    c.add_p[1] = std::uint8_t(rook); c.add_s[1] = std::uint8_t(fl == KING_CASTLE ? to - 1 : to + 1);
    c.n_add = 2;
  }
  if (net_->mirrored && type_of(p) != KING)  // the weight rows of the new square are likely needed soon
    for (int persp = 0; persp < 2; ++persp) {
      const auto ks = nnue::king_state(persp, before.king_sq(Color(persp)), true);
      const char* row = reinterpret_cast<const char*>(net_->l0w.get() + std::size_t(nnue::feature_index_kb(persp, c.add_p[0], to, ks)) * std::size_t(hidden_));
      __builtin_prefetch(row); __builtin_prefetch(row + 64); __builtin_prefetch(row + 128);
    }
  if (type_of(p) == KING && net_->king_buckets())
    c.refresh[us] = nnue::king_state(us, from, net_->mirrored).slot() != nnue::king_state(us, to, net_->mirrored).slot();
}

void Evaluator::push_null() {
  if (!net_) return;
  Change& c = change_[++top_];
  if (!thr_.empty()) thr_[std::size_t(top_)].ok = false;
  c.n_sub = c.n_add = 0;
  c.computed[0] = c.computed[1] = c.refresh[0] = c.refresh[1] = false;
}

void Evaluator::compute(const Position& pos, int persp) {
  if (change_[top_].computed[persp]) return;
  int i = top_;
  while (!change_[i].computed[persp] && !change_[i].refresh[persp]) --i;  // entry 0 is always one of the two
  const bool kb = net_->king_buckets();
  if (!change_[i].computed[persp]) {
    if (kb) {
      U64 bb[12];
      for (int c = 0; c < 2; ++c)
        for (int t = 0; t < 6; ++t) bb[make_piece(Color(c), PieceType(t))] = pos.pieces(Color(c), PieceType(t));
      finny_refresh(persp, bb, pos.king_sq(Color(persp)), acc_ptr(top_, persp));
    } else {
      int f[64];
      const int n = nnue::active_features(pos, persp, f);
      nnue::refresh(*net_, acc_ptr(top_, persp), f, n);
    }
    change_[top_].computed[persp] = true;
    return;
  }
  const nnue::KingState ks = kb ? nnue::king_state(persp, pos.king_sq(Color(persp)), net_->mirrored) : nnue::KingState{};
  auto index = [&](int p, int s) { return kb ? nnue::feature_index_kb(persp, p, s, ks) : nnue::feature_index(persp, p, s); };
  int from = i;  // last computed entry; null moves in between change nothing
  for (int j = i + 1; j <= top_; ++j) {
    const Change& c = change_[j];
    if (!c.n_add) continue;
    nnue::FeatureDelta d;
    d.n_sub = c.n_sub; d.n_add = c.n_add;
    for (int k = 0; k < c.n_sub; ++k) d.sub[k] = index(c.sub_p[k], c.sub_s[k]);
    for (int k = 0; k < c.n_add; ++k) d.add[k] = index(c.add_p[k], c.add_s[k]);
    nnue::update(*net_, acc_ptr(j, persp), acc_ptr(from, persp), d);
    change_[j].computed[persp] = true;
    from = j;
  }
  if (from != top_) {
    std::memcpy(acc_ptr(top_, persp), acc_ptr(from, persp), std::size_t(hidden_) * sizeof(std::int16_t));
    change_[top_].computed[persp] = true;
  }
}

void Evaluator::pop() {
  if (net_) --top_;
}

int Evaluator::evaluate(const Position& pos, int* unc) {
  if (!net_) return bt::evaluate(pos);
  nnue::ThreatDelta d, full;
  int anc = -1;
  bool work = false, diff[2] = {false, false};
  if (net_->num_threats && !thr_[std::size_t(top_)].ok) {  // BT-A5: find the attack rows first
    nnue::ThreatState& st = thr_[std::size_t(top_)];
    anc = top_ - 1;
    while (anc >= 0 && !thr_[std::size_t(anc)].ok) --anc;
    const nnue::ThreatState* from = anc >= 0 ? &thr_[std::size_t(anc)] : nullptr;
    U64 changed;
    nnue::threat_state(pos, from, st, changed);
    if (from) for (int p = 0; p < 2; ++p) diff[p] = from->flip[p] == st.flip[p];
    if ((diff[0] || diff[1]) && !nnue::threat_delta(from, st, changed, *net_, d)) diff[0] = diff[1] = false;
    if (!diff[0] || !diff[1]) nnue::threat_delta(nullptr, st, changed, *net_, full);
    st.ok = work = true;
  }
  compute(pos, 0);
  compute(pos, 1);
  if (g_verify.load(std::memory_order_relaxed) && !top_matches_refresh(pos)) ++g_mismatches;
  const int stm = pos.side;
  if (net_->num_threats) {  // BT-A5: the attack rows live in their own accumulator, updated by the difference to the nearest evaluated ancestor
    const std::size_t H = std::size_t(hidden_), TW = std::size_t(net_->thr_width);
    auto acc = [&](int ply, int p) { return thr_acc_.get() + (std::size_t(ply) * 2 + std::size_t(p)) * TW; };
    if (work)
      for (int p = 0; p < 2; ++p) {
        if (diff[p]) nnue::apply_threat_rows(*net_, acc(top_, p), acc(anc, p), d.add[p], d.n_add, d.sub[p], d.n_sub);
        else nnue::apply_threat_rows(*net_, acc(top_, p), nullptr, full.add[p], full.n_add, nullptr, 0);
      }
    if (TW * 2 <= H) return nnue::evaluate_with_attacks(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), acc(top_, stm), acc(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme));
    alignas(64) std::int16_t sum[2][nnue::MAX_HIDDEN];
    for (int p = 0; p < 2; ++p) {
      const std::int16_t *a = acc_ptr(top_, p), *b = acc(top_, p);
      for (std::size_t k = 0; k < TW; ++k) sum[p][k] = std::int16_t(a[k] + b[k] * (1 << net_->thr_shift));
      if (TW < H) std::memcpy(sum[p] + TW, a + TW, (H - TW) * sizeof(std::int16_t));
    }
    return nnue::evaluate(*net_, sum[stm], sum[stm ^ 1], nnue::output_bucket(pos, net_->bucket_scheme));
  }
  if (unc && net_->deep && !hybrid_) return nnue::evaluate_unc(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme), unc);
  const int v = nnue::evaluate(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme));
  // |nnue| <= EVAL_LIMIT (20000) and |classical| < 5000, far below the mate bound (31872): the sum can never look like a mate score.
  return hybrid_ ? v + bt::evaluate(pos) : v;
}

bool Evaluator::top_matches_refresh(const Position& pos) {
  if (!net_) return true;
  materialize(pos);
  std::vector<std::int16_t> ref(hidden_);
  int f[64];
  for (int persp = 0; persp < 2; ++persp) {
    int n = nnue::active_features(pos, persp, f, net_->king_buckets(), net_->mirrored);
    nnue::refresh_scalar(*net_, ref.data(), f, n);  // independent scalar reference
    if (std::memcmp(ref.data(), acc_ptr(top_, persp), std::size_t(hidden_) * sizeof(std::int16_t)) != 0) return false;
  }
  return true;
}
}  // namespace bt
