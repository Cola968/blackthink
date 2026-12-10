#include "tt.hpp"
#include <algorithm>
#include "search.hpp"

namespace bt {

std::uint64_t TranspositionTable::pack(const TTEntry& e) {
  return std::uint64_t(e.move) | (std::uint64_t(std::uint16_t(e.score)) << 16) | (std::uint64_t(std::uint8_t(e.depth)) << 32) |
         (std::uint64_t(e.bound) << 40) | (std::uint64_t(e.generation) << 48);
}

TTEntry TranspositionTable::unpack(std::uint64_t key, std::uint64_t d) {
  TTEntry e;
  e.key = key;
  e.move = std::uint16_t(d);
  e.score = std::int16_t(std::uint16_t(d >> 16));
  e.depth = std::int8_t(std::uint8_t(d >> 32));
  e.bound = std::uint8_t(d >> 40);
  e.generation = std::uint8_t(d >> 48);
  return e;
}

void TranspositionTable::resize(std::size_t mb) {
  mb = std::clamp<std::size_t>(mb, 1, MAX_MB);
  std::size_t n = mb * 1024 * 1024 / sizeof(TTEntry), pow2 = 1;
  while (pow2 * 2 <= n) pow2 *= 2;
  table_.reset();
  table_ = std::make_unique<Slot[]>(pow2);  // value-initialised: all zero
  size_ = pow2;
  mask_ = pow2 - 1;
  generation_ = 0;
}

void TranspositionTable::clear() {
  for (std::size_t i = 0; i < size_; ++i) {
    table_[i].kx.store(0, std::memory_order_relaxed);
    table_[i].data.store(0, std::memory_order_relaxed);
  }
  generation_ = 0;
}

bool TranspositionTable::probe(U64 key, TTEntry& out) const {
  const Slot& s = table_[key & mask_];
  std::uint64_t d = s.data.load(std::memory_order_relaxed);
  std::uint64_t kx = s.kx.load(std::memory_order_relaxed);
  if ((kx ^ d) != key) return false;
  TTEntry e = unpack(key, d);
  if (e.bound == BOUND_NONE) return false;
  out = e;
  return true;
}

void TranspositionTable::store(U64 key, Move m, int score, int depth, Bound bound) {
  Slot& s = table_[key & mask_];
  std::uint64_t od = s.data.load(std::memory_order_relaxed);
  std::uint64_t okx = s.kx.load(std::memory_order_relaxed);
  bool same = (okx ^ od) == key;
  TTEntry e = unpack(okx ^ od, od);
  // Replace entries from older searches, other positions, shallower results or with an
  // exact bound; otherwise keep the deeper information already stored.
  if (same && e.generation == generation_ && bound != BOUND_EXACT && depth < e.depth - 2) return;
  if (!same || !(m == Move())) e.move = m.v;  // keep a known best move if none is given
  e.key = key;
  e.score = std::int16_t(score);
  e.depth = std::int8_t(std::clamp(depth, -1, 127));
  e.bound = bound;
  e.generation = generation_;
  std::uint64_t nd = pack(e);
  s.data.store(nd, std::memory_order_relaxed);
  s.kx.store(key ^ nd, std::memory_order_relaxed);
}

int TranspositionTable::hashfull() const {
  int used = 0, n = int(std::min<std::size_t>(1000, size_));
  for (int i = 0; i < n; ++i) {
    TTEntry e = unpack(0, table_[i].data.load(std::memory_order_relaxed));
    used += e.bound != BOUND_NONE && e.generation == generation_;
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
}  // namespace bt
