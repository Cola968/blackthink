#pragma once
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <vector>
#include "types.hpp"

namespace bt {
enum Bound : std::uint8_t { BOUND_NONE = 0, BOUND_UPPER = 1, BOUND_LOWER = 2, BOUND_EXACT = 3 };
constexpr int EVAL_NONE = -32700;  // no static evaluation stored (side to move in check)

struct TTEntry {
  std::uint16_t move = 0;
  std::int16_t score = 0;  // mate scores stored relative to this node (see score_to_tt)
  std::int16_t eval = EVAL_NONE;  // uncorrected static evaluation
  std::int8_t depth = 0;
  std::uint8_t bound = BOUND_NONE;
  std::uint8_t generation = 0;
  bool pv = false;
  Move tt_move() const { Move m; m.v = move; return m; }
};

// Four-way transposition table in 64-byte clusters; the full 64-bit key is verified. Lazy SMP: slots are lock-free (key XOR data); a torn pair fails
// the key check and is a miss.
class TranspositionTable {
 public:
  static constexpr std::size_t DEFAULT_MB = 16;
  static constexpr std::size_t MAX_MB = 65536;
  explicit TranspositionTable(std::size_t mb = DEFAULT_MB) { resize(mb); }
  void resize(std::size_t mb);  // clears the table (detaches from any sharing copy)
  void clear();
  void new_search() { s_->generation.fetch_add(1, std::memory_order_relaxed); }
  bool probe(U64 key, std::uint8_t halfmove, TTEntry& out) const;
  void store(U64 key, std::uint8_t halfmove, Move m, int score, int eval, int depth, Bound bound, bool pv);
  void prefetch(U64 key) const { __builtin_prefetch(&base_[index(key)]); }
  int hashfull() const;  // permille of sampled slots used in the current search
  std::size_t entries() const { return clusters_ * 4; }
  TranspositionTable share() const { return *this; }  // helper threads share the storage and the generation counter

 private:
  struct Slot { std::atomic<U64> kx{0}; std::atomic<U64> data{0}; };
  struct alignas(64) Cluster { Slot s[4]; };
  static_assert(sizeof(Cluster) == 64);
  struct Storage {
    std::vector<Cluster> clusters;
    std::atomic<std::uint8_t> generation{0};
  };
  std::size_t index(U64 key) const { return std::size_t((unsigned __int128)(key) * clusters_ >> 64); }
  std::shared_ptr<Storage> s_;
  Cluster* base_ = nullptr;
  std::size_t clusters_ = 0;
};

// Mate scores are path dependent: convert "mate in N from the root" <-> "from this node".
int score_to_tt(int score, int ply);
int score_from_tt(int score, int ply);
// A mate score from the table is only usable if the mating line ends before the 50-move draw.
bool tt_mate_usable(int stored, int halfmove);
}  // namespace bt
