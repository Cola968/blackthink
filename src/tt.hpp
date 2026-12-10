#pragma once
#include <cstddef>
#include <cstdint>
#include <vector>
#include "types.hpp"

namespace bt {
enum Bound : std::uint8_t { BOUND_NONE = 0, BOUND_UPPER = 1, BOUND_LOWER = 2, BOUND_EXACT = 3 };

struct TTEntry {
  U64 key = 0;
  std::uint16_t move = 0;
  std::int16_t score = 0;  // mate scores stored relative to this node (see score_to_tt)
  std::int8_t depth = 0;
  std::uint8_t bound = BOUND_NONE;
  std::uint8_t generation = 0;
  Move tt_move() const { Move m; m.v = move; return m; }
};
static_assert(sizeof(TTEntry) == 16, "TTEntry should stay 16 bytes");

struct alignas(64) TTCluster { TTEntry entry[4]; };
static_assert(sizeof(TTCluster) == 64);
// Single-thread candidate only. Full 64-bit keys; four cache-local ways.
// This does not authorize concurrent access from Lazy SMP.
class TranspositionTable {
 public:
  static constexpr std::size_t DEFAULT_MB = 16;
  static constexpr std::size_t MAX_MB = 4096;
  explicit TranspositionTable(std::size_t mb = DEFAULT_MB) { resize(mb); }
  void resize(std::size_t mb);  // rounds down to a power-of-two entry count; clears the table
  void clear();
  void new_search() { ++generation_; }
  bool probe(U64 key, TTEntry& out) const;
  void store(U64 key, Move m, int score, int depth, Bound bound);
  // Separately gated experiment: define BT_TT_PREFETCH at compile time.
  void prefetch(U64 key) const {
#if defined(BT_TT_PREFETCH) && (defined(__GNUC__) || defined(__clang__))
    __builtin_prefetch(&table_[key & mask_], 0, 1);
#else
    (void)key;
#endif
  }
  int hashfull() const;  // permille of sampled slots used in the current search
  std::size_t entries() const { return table_.size() * 4; }

 private:
  std::vector<TTCluster> table_;
  std::size_t mask_ = 0;
  std::uint8_t generation_ = 0;
};

// Mate scores are path dependent: convert "mate in N from the root" <-> "from this node".
int score_to_tt(int score, int ply);
int score_from_tt(int score, int ply);
}  // namespace bt

