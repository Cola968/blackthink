#pragma once
#include <cstddef>
#if defined(_MSC_VER) && (defined(_M_X64) || defined(_M_IX86))
#include <xmmintrin.h>
#endif
#include <array>
#include <atomic>
#include <thread>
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

// Single-entry-per-slot transposition table; the full 64-bit key is stored for verification.
class TranspositionTable {
 public:
  static constexpr std::size_t DEFAULT_MB = 16;
  static constexpr std::size_t MAX_MB = 4096;
  explicit TranspositionTable(std::size_t mb = DEFAULT_MB) { resize(mb); }
  void resize(std::size_t mb);  // rounds down to a power-of-two entry count; clears the table
  void clear();
  void new_search() { ++generation_; }
  // Only toggle while all search threads are stopped.
  void set_shared(bool on) { shared_ = on; }
  // Alternate encoding, selected only outside searches. Full key, two atomic words.
  void set_atomic_mode(bool on);
  bool atomic_mode() const { return atomic_mode_; }
  inline void prefetch(U64 key) const {
#if defined(__GNUC__) || defined(__clang__)
    const void* p = atomic_mode_ ? static_cast<const void*>(&atomic_table_[key & mask_]) : static_cast<const void*>(&table_[key & mask_]);
    __builtin_prefetch(p, 0, 1);
#elif defined(_MSC_VER) && (defined(_M_X64) || defined(_M_IX86))
    const char* p = atomic_mode_ ? reinterpret_cast<const char*>(&atomic_table_[key & mask_]) : reinterpret_cast<const char*>(&table_[key & mask_]);
    _mm_prefetch(p, _MM_HINT_T1);
#else
    (void)key;
#endif
  }
  bool probe(U64 key, TTEntry& out) const;
  void store(U64 key, Move m, int score, int depth, Bound bound);
  int hashfull() const;  // permille of sampled slots used in the current search
  std::size_t entries() const { return atomic_mode_ ? atomic_table_.size() : table_.size(); }

 private:
  static constexpr std::size_t STRIPES = 4096;
  struct alignas(64) Stripe { std::atomic_flag lock = ATOMIC_FLAG_INIT; };
  mutable std::array<Stripe, STRIPES> stripes_{};
  bool shared_ = false;
  struct Guard {
    std::atomic_flag* flag = nullptr;
    Guard(const TranspositionTable& tt, std::size_t index) {
      if (!tt.shared_) return;
      flag = &tt.stripes_[index & (STRIPES - 1)].lock;
      while (flag->test_and_set(std::memory_order_acquire)) {
        while (flag->test(std::memory_order_relaxed)) std::this_thread::yield();
      }
    }
    ~Guard() { if (flag) flag->clear(std::memory_order_release); }
    Guard(const Guard&) = delete;
    Guard& operator=(const Guard&) = delete;
  };
  struct alignas(16) AtomicSlot { mutable U64 verifier = 0, payload = 0; };
  static_assert(sizeof(AtomicSlot) == 16);
  static_assert(std::atomic_ref<U64>::is_always_lock_free, "V11 requires lock-free 64-bit atomics");
  std::vector<AtomicSlot> atomic_table_;
  bool atomic_mode_ = false;
  std::size_t mb_ = DEFAULT_MB;
  static U64 pack(const TTEntry& e);
  static TTEntry unpack(U64 key, U64 payload);
  bool probe_atomic(U64 key, TTEntry& out) const;
  void store_atomic(U64 key, Move m, int score, int depth, Bound bound);
  std::vector<TTEntry> table_;
  std::size_t mask_ = 0;
  std::uint8_t generation_ = 0;
};

// Mate scores are path dependent: convert "mate in N from the root" <-> "from this node".
int score_to_tt(int score, int ply);
int score_from_tt(int score, int ply);
}  // namespace bt

