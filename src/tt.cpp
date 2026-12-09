#include "tt.hpp"
#include <algorithm>
#include "search.hpp"

namespace bt {

void TranspositionTable::resize(std::size_t mb) {
  mb = std::clamp<std::size_t>(mb, 1, MAX_MB);
  mb_ = mb;
  std::size_t n = mb * 1024 * 1024 / sizeof(TTEntry), pow2 = 1;
  while (pow2 * 2 <= n) pow2 *= 2;
  if (atomic_mode_) {
    std::vector<AtomicSlot> next(pow2);
    atomic_table_.swap(next);
    std::vector<TTEntry>().swap(table_);
  } else {
    std::vector<TTEntry> next(pow2);
    table_.swap(next);
    std::vector<AtomicSlot>().swap(atomic_table_);
  }
  mask_ = pow2 - 1;
  generation_ = 0;
}

void TranspositionTable::clear() {
  if (atomic_mode_) std::fill(atomic_table_.begin(), atomic_table_.end(), AtomicSlot{});
  else std::fill(table_.begin(), table_.end(), TTEntry{});
  generation_ = 0;
}

bool TranspositionTable::probe(U64 key, TTEntry& out) const {
  if (atomic_mode_) return probe_atomic(key, out);
  Guard guard(*this, key & mask_);
  const TTEntry& e = table_[key & mask_];
  if (e.bound == BOUND_NONE || e.key != key) return false;
  out = e;
  return true;
}

void TranspositionTable::store(U64 key, Move m, int score, int depth, Bound bound) {
  if (atomic_mode_) { store_atomic(key, m, score, depth, bound); return; }
  Guard guard(*this, key & mask_);
  TTEntry& e = table_[key & mask_];
  // Replace entries from older searches, other positions, shallower results or with an
  // exact bound; otherwise keep the deeper information already stored.
  bool same = e.key == key;
  if (same && e.generation == generation_ && bound != BOUND_EXACT && depth < e.depth - 2) return;
  if (!same || !(m == Move())) e.move = m.v;  // keep a known best move if none is given
  e.key = key;
  e.score = std::int16_t(score);
  e.depth = std::int8_t(std::clamp(depth, -1, 127));
  e.bound = bound;
  e.generation = generation_;
}

void TranspositionTable::set_atomic_mode(bool on) {
  if (on == atomic_mode_) return;
  const bool old = atomic_mode_;
  atomic_mode_ = on;
  try { resize(mb_); }
  catch (...) { atomic_mode_ = old; throw; }
}

U64 TranspositionTable::pack(const TTEntry& e) {
  return U64(e.move) | (U64(std::uint16_t(e.score)) << 16) |
      (U64(std::uint8_t(e.depth)) << 32) | (U64(e.bound) << 40) | (U64(e.generation) << 48);
}
TTEntry TranspositionTable::unpack(U64 key, U64 v) {
  TTEntry e;
  e.key = key; e.move = std::uint16_t(v); e.score = std::int16_t(v >> 16);
  e.depth = std::int8_t(v >> 32); e.bound = std::uint8_t(v >> 40); e.generation = std::uint8_t(v >> 48);
  return e;
}
bool TranspositionTable::probe_atomic(U64 key, TTEntry& out) const {
  auto& slot = atomic_table_[key & mask_];
  auto check = std::atomic_ref<U64>(slot.verifier);
  auto data = std::atomic_ref<U64>(slot.payload);
  const U64 a = check.load(std::memory_order_acquire);
  const U64 v = data.load(std::memory_order_relaxed);
  const U64 b = check.load(std::memory_order_acquire);
  if (a != b || (a ^ v) != key) return false;
  auto e = unpack(key, v);
  if (e.bound < BOUND_UPPER || e.bound > BOUND_EXACT) return false;
  out = e;
  return true;
}
void TranspositionTable::store_atomic(U64 key, Move m, int score, int depth, Bound bound) {
  TTEntry e;
  const bool same = probe_atomic(key, e);
  if (same && e.generation == generation_ && bound != BOUND_EXACT && depth < e.depth - 2) return;
  if (!same || !(m == Move())) e.move = m.v;
  e.score = std::int16_t(score); e.depth = std::int8_t(std::clamp(depth, -1, 127));
  e.bound = bound; e.generation = generation_;
  const U64 v = pack(e);
  auto& slot = atomic_table_[key & mask_];
  std::atomic_ref<U64>(slot.payload).store(v, std::memory_order_relaxed);
  std::atomic_ref<U64>(slot.verifier).store(key ^ v, std::memory_order_release);
}
int TranspositionTable::hashfull() const {
  if (atomic_mode_) {
    const int n = int(std::min<std::size_t>(1000, atomic_table_.size()));
    int used = 0;
    for (int i = 0; i < n; ++i) {
      auto e = unpack(0, std::atomic_ref<U64>(atomic_table_[i].payload).load(std::memory_order_relaxed));
      used += e.bound != BOUND_NONE && e.generation == generation_;
    }
    return n ? used * 1000 / n : 0;
  }
  int used = 0, n = int(std::min<std::size_t>(1000, table_.size()));
  for (int i = 0; i < n; ++i) {
    Guard guard(*this, i);
    used += table_[i].bound != BOUND_NONE && table_[i].generation == generation_;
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

