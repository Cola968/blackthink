#include "tt.hpp"
#include <algorithm>
#include "search.hpp"

namespace bt {

U64 TranspositionTable::pack(Move m, int score, int depth, Bound b, std::uint8_t gen) {
  return U64(m.v) | (U64(std::uint16_t(std::int16_t(score))) << 16) | (U64(std::uint8_t(std::int8_t(std::clamp(depth, -1, 127)))) << 32) |
         (U64(std::uint8_t(b)) << 40) | (U64(gen) << 48);
}

TTEntry TranspositionTable::unpack(U64 key, U64 d) {
  TTEntry e;
  e.key = key;
  e.move = std::uint16_t(d & 0xFFFF);
  e.score = std::int16_t((d >> 16) & 0xFFFF);
  e.depth = std::int8_t((d >> 32) & 0xFF);
  e.bound = std::uint8_t((d >> 40) & 0xFF);
  e.generation = std::uint8_t((d >> 48) & 0xFF);
  e.halfmove = std::uint8_t(d >> 56);
  return e;
}

void TranspositionTable::resize(std::size_t mb) {
  mb = std::clamp<std::size_t>(mb, 1, MAX_MB);
  std::size_t n = mb * 1024 * 1024 / sizeof(TTEntry), pow2 = 1;
  while (pow2 * 2 <= n) pow2 *= 2;
  s_ = std::make_shared<Storage>();
  s_->slots = std::vector<Slot>(pow2);
  mask_ = pow2 - 1;
}

void TranspositionTable::clear() {
  for (auto& s : s_->slots) { s.kx.store(0, std::memory_order_relaxed); s.data.store(0, std::memory_order_relaxed); }
  s_->generation.store(0, std::memory_order_relaxed);
}

// Rule-50 context only matters when a 50-move draw can be reached inside the search horizon: below the threshold every position shares one
// bucket (full transposition sharing, no search-efficiency loss), from the threshold on the exact halfmove clock separates entries. The bucket is
// part of the 64-bit data word that the XOR key protects, so a reader can never combine a score with another thread's clock context.
static inline std::uint8_t hm_bucket(std::uint8_t h) { return h < 64 ? std::uint8_t(0) : h; }

bool TranspositionTable::probe(U64 key, std::uint8_t halfmove, TTEntry& out) const {
  halfmove = hm_bucket(halfmove);
  const Slot& s = s_->slots[key & mask_];
  const U64 d = s.data.load(std::memory_order_relaxed), kx = s.kx.load(std::memory_order_relaxed);
  if ((kx ^ d) != key || std::uint8_t(d >> 56) != halfmove) return false;  // other position or clock context, or a torn pair written by two threads
  TTEntry e = unpack(key, d);
  if (e.bound == BOUND_NONE) return false;
  out = e;
  return true;
}

#ifdef BT_AG03_QTT_DIAG
static thread_local std::uint64_t qkeep_rejections = 0;
std::uint64_t tt_qkeep_rejections() { return qkeep_rejections; }
void tt_qkeep_reset() { qkeep_rejections = 0; }
#endif

void TranspositionTable::store(U64 key, std::uint8_t halfmove, Move m, int score, int depth, Bound bound, bool keep_deep_qexact) {
  halfmove = hm_bucket(halfmove);
  Slot& s = s_->slots[key & mask_];
  const std::uint8_t gen = s_->generation.load(std::memory_order_relaxed);
  const U64 od = s.data.load(std::memory_order_relaxed), okx = s.kx.load(std::memory_order_relaxed);
  const bool same = (okx ^ od) == key && std::uint8_t(od >> 56) == halfmove;
  const TTEntry old = unpack(key, od);
  // Replace entries from older searches, other positions or clock contexts, shallower results or with an
  // exact bound; otherwise keep the deeper information already stored.
  if (same && old.generation == gen && bound != BOUND_EXACT && depth < old.depth - 2) return;
  // Unlike nonexact depth-zero writes, an EXACT horizon value previously could
  // displace any deeper same-generation bound. Preserve only a depth>=4 nonmate
  // LOWER/UPPER entry in the exact same clock bucket, not old generations,
  // collisions, EXACT entries or main-search stores. Search itself is unchanged.
  if (keep_deep_qexact && depth == 0 && bound == BOUND_EXACT && same && old.generation == gen &&
      old.depth >= 4 && (old.bound == BOUND_LOWER || old.bound == BOUND_UPPER) &&
      std::abs(int(old.score)) < VALUE_MATE_BOUND) {
#ifdef BT_AG03_QTT_DIAG
    ++qkeep_rejections;
#endif
    return;
  }
  Move keep;
  keep.v = (!same || !(m == Move())) ? m.v : old.move;  // keep a known best move if none is given
  const U64 nd = pack(keep, score, depth, bound, gen) | (U64(halfmove) << 56);
  s.data.store(nd, std::memory_order_relaxed);
  s.kx.store(key ^ nd, std::memory_order_relaxed);
}

int TranspositionTable::hashfull() const {
  int used = 0, n = int(std::min<std::size_t>(1000, s_->slots.size()));
  const std::uint8_t gen = s_->generation.load(std::memory_order_relaxed);
  for (int i = 0; i < n; ++i) {
    const U64 d = s_->slots[i].data.load(std::memory_order_relaxed);
    used += ((d >> 40) & 0xFF) != BOUND_NONE && std::uint8_t((d >> 48) & 0xFF) == gen;
  }
  return n ? used * 1000 / n : 0;
}

int score_to_tt(int score, int ply) {
  if (score >= VALUE_MATE_BOUND) return score + ply;
  if (score <= -VALUE_MATE_BOUND) return score - ply;
  return score;
}

int score_from_tt(int score, int ply) {
  if (score >= VALUE_MATE_BOUND) return score - ply;
  if (score <= -VALUE_MATE_BOUND) return score + ply;
  return score;
}

bool tt_mate_usable(int stored, int halfmove) {
  const int a = stored < 0 ? -stored : stored;
  return a < VALUE_MATE_BOUND || halfmove + (VALUE_MATE - a) < 100;
}
}  // namespace bt
