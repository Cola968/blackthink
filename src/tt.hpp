#pragma once
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <vector>
#include <utility>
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
  TranspositionTable(const TranspositionTable&) = default;
  TranspositionTable& operator=(const TranspositionTable&) = default;
  // The alias is valid only while this handle owns the storage.
  TranspositionTable(TranspositionTable&& other) noexcept
      : s_(std::move(other.s_)), slots_(std::exchange(other.slots_, nullptr)),
        mask_(std::exchange(other.mask_, 0)) {}
  TranspositionTable& operator=(TranspositionTable&& other) noexcept {
    if (this != &other) {
      s_ = std::move(other.s_);
      slots_ = std::exchange(other.slots_, nullptr);
      mask_ = std::exchange(other.mask_, 0);
    }
    return *this;
  }
  void resize(std::size_t mb);  // rounds down to a power-of-two entry count; clears the table (detaches from any sharing copy)
  void clear();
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
  // Storage::slots is allocated exactly once, in resize(), and never resized
  // afterward. Copies share the owner and the immutable base address.
  Slot* slots_ = nullptr;
  std::size_t mask_ = 0;
  static U64 pack(Move m, int score, int depth, Bound b, std::uint8_t gen);
  static TTEntry unpack(U64 key, U64 data);
};

// Mate scores are path dependent: convert "mate in N from the root" <-> "from this node".
int score_to_tt(int score, int ply);
int score_from_tt(int score, int ply);
// A mate score read from the table is only usable if the mating line ends before the 50-move draw: entries with halfmove < 64 share one
// bucket (hm_bucket), so a long mate found at a low clock must not be reused near the 100-halfmove boundary.
// `stored` is the node-relative score as kept in the table (TTEntry::score): the mate distance from THIS node is VALUE_MATE - |stored|.
bool tt_mate_usable(int stored, int halfmove);
}  // namespace bt
