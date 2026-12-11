#include "tt.hpp"
#include <algorithm>
#include "search.hpp"

namespace bt {

void TranspositionTable::resize(std::size_t mb) {
  mb = std::clamp<std::size_t>(mb, 1, MAX_MB);
  std::size_t n = mb * 1024 * 1024 / sizeof(TTEntry), pow2 = 1;
  while (pow2 * 2 <= n) pow2 *= 2;
  table_.assign(pow2, TTEntry{});
  table_.shrink_to_fit();
  mask_ = pow2 - 1;
  generation_ = 0;
}

void TranspositionTable::clear() {
  std::fill(table_.begin(), table_.end(), TTEntry{});
  generation_ = 0;
}

// Rule-50 context only matters when a 50-move draw can be reached inside the search horizon: below the threshold every position shares one
// bucket (full transposition sharing, no search-efficiency loss), from the threshold on the exact halfmove clock separates entries.
static inline std::uint8_t hm_bucket(std::uint8_t h) { return h < 64 ? std::uint8_t(0) : h; }

bool TranspositionTable::probe(U64 key, std::uint8_t halfmove, TTEntry& out) const {
  halfmove = hm_bucket(halfmove);
  const TTEntry& e = table_[key & mask_];
  if (e.bound == BOUND_NONE || e.key != key || e.halfmove != halfmove) return false;
  out = e;
  return true;
}

void TranspositionTable::store(U64 key, std::uint8_t halfmove, Move m, int score, int depth, Bound bound) {
  halfmove = hm_bucket(halfmove);
  TTEntry& e = table_[key & mask_];
  // Replace entries from older searches, other positions, shallower results or with an
  // exact bound; otherwise keep the deeper information already stored.
  bool same = e.key == key && e.halfmove == halfmove;
  if (same && e.generation == generation_ && bound != BOUND_EXACT && depth < e.depth - 2) return;
  if (!same || !(m == Move())) e.move = m.v;  // keep a known best move if none is given
  e.key = key;
  e.halfmove = halfmove;
  e.score = std::int16_t(score);
  e.depth = std::int8_t(std::clamp(depth, -1, 127));
  e.bound = bound;
  e.generation = generation_;
}

int TranspositionTable::hashfull() const {
  int used = 0, n = int(std::min<std::size_t>(1000, table_.size()));
  for (int i = 0; i < n; ++i) used += table_[i].bound != BOUND_NONE && table_[i].generation == generation_;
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
