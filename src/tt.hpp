#pragma once
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <stdexcept>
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
  std::uint8_t halfmove = 0;  // rule-50 context; position Zobrist key intentionally omits this counter
  Move tt_move() const { Move m; m.v = move; return m; }
};
static_assert(sizeof(TTEntry) == 16, "TTEntry should stay 16 bytes");

// Single-entry-per-slot transposition table; the full 64-bit key is stored for verification.
// Lazy SMP: the storage is shared between search threads (copying a TranspositionTable shares it) and every slot is lock-free: two relaxed atomics
// `kx = key ^ data` and `data` (Hyatt's XOR scheme). A torn read/write of the pair fails the key check and is simply a miss, so no thread can
// ever see a mixed entry. With one thread the behaviour is identical to a plain table.
class TranspositionTable {
 public:
  static constexpr std::size_t DEFAULT_MB = 16;
  static constexpr std::size_t MAX_MB = 4096;
  explicit TranspositionTable(std::size_t mb = DEFAULT_MB) { resize(mb); }
  void resize(std::size_t mb);  // rounds down to a power-of-two entry count; clears the table (detaches from any sharing copy)
  void clear();
  // Only for exclusive direct fixed-node generation; never enable on SMP.
  void enable_sparse_clear();
  TranspositionTable(const TranspositionTable& other) { *this = other; }
  TranspositionTable& operator=(const TranspositionTable& other) {
    if (this == &other) return *this;
    if (other.sparse_clear_) throw std::logic_error("cannot share sparse-clear TT");
    s_ = other.s_; mask_ = other.mask_;
    sparse_clear_ = false; dirty_.clear();
    return *this;
  }
  void new_search() { s_->generation.fetch_add(1, std::memory_order_relaxed); }
  bool probe(U64 key, std::uint8_t halfmove, TTEntry& out) const;
  void store(U64 key, std::uint8_t halfmove, Move m, int score, int depth, Bound bound);
  int hashfull() const;  // permille of sampled slots used in the current search
  std::size_t entries() const { return s_->slots.size(); }
  // Lazy SMP helper threads search through a copy that shares this table's storage (and generation counter).
  TranspositionTable share() const { TranspositionTable t(*this); return t; }

 private:
  struct Slot { std::atomic<U64> kx{0}; std::atomic<U64> data{0}; };
  struct Storage {
    std::vector<Slot> slots;
    std::atomic<std::uint8_t> generation{0};
  };
  static_assert(sizeof(Slot) == 16, "a TT slot (key XOR data + data) must stay 16 bytes");
  std::shared_ptr<Storage> s_;
  std::size_t mask_ = 0;
  bool sparse_clear_ = false;
  std::vector<std::uint32_t> dirty_;
  static U64 pack(Move m, int score, int depth, Bound b, std::uint8_t gen);
  static TTEntry unpack(U64 key, U64 data);
};

// Mate scores are path dependent: convert "mate in N from the root" <-> "from this node".
int score_to_tt(int score, int ply);
int score_from_tt(int score, int ply);
}  // namespace bt
