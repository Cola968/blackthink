#include "tt.hpp"
#include <algorithm>
#include "search.hpp"

namespace bt {
namespace {
constexpr int GENS = 32;
U64 pack(Move m, int score, int eval, int depth, Bound b, int gen, bool pv) {
  return U64(m.v) | (U64(std::uint16_t(std::int16_t(score))) << 16) | (U64(std::uint16_t(std::int16_t(eval))) << 32) |
         (U64(std::uint8_t(std::int8_t(std::clamp(depth, -8, 127)))) << 48) | (U64(b | (pv ? 4 : 0) | (gen << 3)) << 56);
}
TTEntry unpack(U64 d) {
  TTEntry e;
  e.move = std::uint16_t(d);
  e.score = std::int16_t(d >> 16);
  e.eval = std::int16_t(d >> 32);
  e.depth = std::int8_t(d >> 48);
  const int x = int(d >> 56);
  e.bound = std::uint8_t(x & 3);
  e.pv = x & 4;
  e.generation = std::uint8_t(x >> 3);
  return e;
}
// Close to the 50-move draw the clock is part of the key; below that every position shares one entry.
U64 mix(U64 key, std::uint8_t hm) { return hm < 64 ? key : key ^ (U64(hm >> 2) * 0x9E3779B97F4A7C15ULL); }
}  // namespace

void TranspositionTable::resize(std::size_t mb) {
  mb = std::clamp<std::size_t>(mb, 1, MAX_MB);
  clusters_ = mb * 1024 * 1024 / sizeof(Cluster);
  s_.reset();
  s_ = std::make_shared<Storage>();
  s_->clusters = std::vector<Cluster>(clusters_);
  base_ = s_->clusters.data();
}

void TranspositionTable::clear() {
  for (auto& c : s_->clusters)
    for (auto& s : c.s) { s.kx.store(0, std::memory_order_relaxed); s.data.store(0, std::memory_order_relaxed); }
  s_->generation.store(0, std::memory_order_relaxed);
}

bool TranspositionTable::probe(U64 key, std::uint8_t halfmove, TTEntry& out) const {
  key = mix(key, halfmove);
  for (const Slot& s : base_[index(key)].s) {
    const U64 d = s.data.load(std::memory_order_relaxed);
    if ((s.kx.load(std::memory_order_relaxed) ^ d) != key || !d) continue;
    out = unpack(d);
    return true;
  }
  return false;
}

void TranspositionTable::store(U64 key, std::uint8_t halfmove, Move m, int score, int eval, int depth, Bound bound, bool pv) {
  key = mix(key, halfmove);
  const int gen = s_->generation.load(std::memory_order_relaxed) % GENS;
  Slot* best = nullptr;
  int best_value = 1 << 20;
  for (Slot& s : base_[index(key)].s) {
    const U64 d = s.data.load(std::memory_order_relaxed);
    const TTEntry e = unpack(d);
    if ((s.kx.load(std::memory_order_relaxed) ^ d) == key && d) {
      if (m == Move()) m = e.tt_move();  // keep a known best move if none is given
      if (bound != BOUND_EXACT && e.bound != BOUND_NONE && e.generation == gen && depth + 4 + 2 * pv <= e.depth) return;
      best = &s;
      break;
    }
    const int value = !d ? -(1 << 19) : e.depth - 8 * ((gen - e.generation + GENS) % GENS);
    if (value < best_value) best_value = value, best = &s;
  }
  const U64 nd = pack(m, score, eval, depth, bound, gen, pv);
  best->data.store(nd, std::memory_order_relaxed);
  best->kx.store(key ^ nd, std::memory_order_relaxed);
}

int TranspositionTable::hashfull() const {
  int used = 0;
  const int n = int(std::min<std::size_t>(250, clusters_)), gen = s_->generation.load(std::memory_order_relaxed) % GENS;
  for (int i = 0; i < n; ++i)
    for (const Slot& s : base_[i].s) {
      const TTEntry e = unpack(s.data.load(std::memory_order_relaxed));
      used += e.bound != BOUND_NONE && e.generation == gen;
    }
  return n ? used * 1000 / (4 * n) : 0;
}

int score_to_tt(int score, int ply) { return score >= VALUE_MATE_BOUND ? score + ply : score <= -VALUE_MATE_BOUND ? score - ply : score; }
int score_from_tt(int score, int ply) { return score >= VALUE_MATE_BOUND ? score - ply : score <= -VALUE_MATE_BOUND ? score + ply : score; }

bool tt_mate_usable(int stored, int halfmove) {
  const int a = stored < 0 ? -stored : stored;
  return a < VALUE_MATE_BOUND || halfmove + (VALUE_MATE - a) < 100;
}
}  // namespace bt
