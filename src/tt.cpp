#include "tt.hpp"
#include <algorithm>
#include "search.hpp"

namespace bt {

void TranspositionTable::resize(std::size_t mb) {
  mb = std::clamp<std::size_t>(mb, 1, MAX_MB);
  std::size_t n = mb * 1024 * 1024 / sizeof(TTCluster), pow2 = 1;
  while (pow2 * 2 <= n) pow2 *= 2;
  table_.assign(pow2, TTCluster{});
  table_.shrink_to_fit();
  mask_ = pow2 - 1;
  generation_ = 0;
}

void TranspositionTable::clear() {
  std::fill(table_.begin(), table_.end(), TTCluster{});
  generation_ = 0;
}

bool TranspositionTable::probe(U64 key, TTEntry& out) const {
  const auto lock=guard(key & mask_);
  for (const TTEntry& e : table_[key & mask_].entry) {
    if (e.bound != BOUND_NONE && e.key == key) { out=e; return true; }
  }
  return false;
}

void TranspositionTable::store(U64 key, Move m, int score, int depth, Bound bound) {
  const auto lock=guard(key & mask_);
  TTEntry* slot = nullptr;
  auto& cluster = table_[key & mask_];
  // Prefer existing same key, then an empty way, then shallow/old.
  for (auto& e : cluster.entry)
    if (e.bound!=BOUND_NONE && e.key==key) { slot=&e; break; }
  if (!slot) for (auto& e : cluster.entry)
    if (e.bound==BOUND_NONE) { slot=&e; break; }
  if (!slot) {
    auto quality = [&](const TTEntry& e) {
      const auto age=std::uint8_t(generation_-e.generation);
      return int(e.depth)-8*int(age);
    };
    slot=&cluster.entry[0];
    for(auto& e : cluster.entry)
      if (quality(e)<quality(*slot)) slot=&e;
  }
  TTEntry& e = *slot;
  // Replace entries from older searches, other positions, shallower results or with an
  // exact bound; otherwise keep the deeper information already stored.
  bool same = e.bound != BOUND_NONE && e.key == key;
  if (same && e.generation == generation_ && bound != BOUND_EXACT && depth < e.depth - 2) return;
  if (!same || !(m == Move())) e.move = m.v;  // keep a known best move if none is given
  e.key = key;
  e.score = std::int16_t(score);
  e.depth = std::int8_t(std::clamp(depth, -1, 127));
  e.bound = bound;
  e.generation = generation_;
}

int TranspositionTable::hashfull() const {
  int used = 0, n = int(std::min<std::size_t>(1000, entries()));
  for (int i = 0; i < n; ++i) {
    const auto lock=guard(i/4);
    const auto& e=table_[i/4].entry[i%4];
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

