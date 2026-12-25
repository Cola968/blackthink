#pragma once
// Blackthink isolated research prototype. No production integration or format change.
// All feature counts are explicit pair/structure observations on pawn bitboards;
// this direct integer residual head is disabled by default, not a wider NNUE.
#include <array>
#include <bit>
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <limits>

namespace bt::research_pawn_relation {
using Board = std::uint64_t;
constexpr int FEATURES = 32, GROUPS = 4;
constexpr int RES_Q = 8, MAX_WEIGHT = 64 * RES_Q, MAX_RESIDUAL_CP = 128;
constexpr int MAX_ABS_FEATURE = 16;
static_assert(FEATURES * MAX_WEIGHT * MAX_ABS_FEATURE < std::numeric_limits<std::int32_t>::max());
enum Kind : int {
  SUPPORT_EDGES, PHALANX_EDGES, ENEMY_CONTACT_EDGES, ENEMY_PAWN_BLOCKED,
  PASSED, SUPPORTED_PASSED, ISOLATED, OWN_PAWN_AHEAD_SAME_FILE
};
using Features = std::array<std::int16_t, FEATURES>;
using Weights = std::array<std::int16_t, FEATURES>;
constexpr Board OUTER_RANKS = UINT64_C(0xff000000000000ff);
constexpr Board FILE_A = UINT64_C(0x0101010101010101);

inline void validate_board(Board white, Board black) {
  if ((white & black) || ((white | black) & OUTER_RANKS) ||
      std::popcount(white) > 8 || std::popcount(black) > 8)
    throw std::invalid_argument("invalid pawn bitboards");
}
constexpr int feature_index(Kind k, int g) { return int(k) * GROUPS + g; }
constexpr int group(int oriented_rank) {
  return oriented_rank <= 2 ? 0 : (oriented_rank <= 4 ? 1 : (oriented_rank == 5 ? 2 : 3));
}
inline bool test(Board p, int f, int r) {
  return f >= 0 && f < 8 && r >= 0 && r < 8 && ((p >> (8*r+f)) & UINT64_C(1));
}
inline Board file_mask(int f) {
  return (f >= 0 && f < 8) ? (FILE_A << f) : Board{0};
}
inline Features counts(Board own, Board enemy, bool black_side) {
  Features a{};
  const int d = black_side ? -1 : 1;
  for (Board p = own; p; p &= p-1) {
    const int sq = std::countr_zero(p), f = sq&7, r = sq>>3;
    const int g = group(black_side ? 7-r : r);
    const int support = int(test(own,f-1,r-d))+int(test(own,f+1,r-d));
    const int contact = int(test(enemy,f-1,r+d))+int(test(enemy,f+1,r+d));
    // Each same-rank pair counted once, from its leftmost pawn. This is mirror invariant.
    const int phalanx = int(test(own,f+1,r));
    const int blocked = int(test(enemy,f,r+d));
    const Board adjacent = file_mask(f-1)|file_mask(f+1);
    // Enemy ahead means strictly further from own back rank across adjacent/own files.
    const Board ahead = black_side ? ((UINT64_C(1) << (8*r))-1)
                                  : (~Board{0} << (8*(r+1)));
    const bool passed = !(enemy & ahead & (adjacent|file_mask(f)));
    const bool isolated = !(own & adjacent);
    const bool doubled_forward = bool(own & ahead & file_mask(f));
    a[feature_index(SUPPORT_EDGES,g)] += support;
    a[feature_index(PHALANX_EDGES,g)] += phalanx;
    a[feature_index(ENEMY_CONTACT_EDGES,g)] += contact;
    a[feature_index(ENEMY_PAWN_BLOCKED,g)] += blocked;
    a[feature_index(PASSED,g)] += passed;
    a[feature_index(SUPPORTED_PASSED,g)] += passed && support>0;
    a[feature_index(ISOLATED,g)] += isolated;
    a[feature_index(OWN_PAWN_AHEAD_SAME_FILE,g)] += doubled_forward;
  }
  return a;
}
inline Features signed_white(Board white, Board black) {
  validate_board(white,black);
  const auto w=counts(white,black,false), b=counts(black,white,true);
  Features x{};
  for (int i=0;i<FEATURES;++i) {
    x[i]=w[i]-b[i];
    if (x[i] < -MAX_ABS_FEATURE || x[i] > MAX_ABS_FEATURE)
      throw std::logic_error("feature bound violated");
  }
  return x;
}
inline void validate_weights(const Weights& w) {
  for (auto v:w) if (v < -MAX_WEIGHT || v > MAX_WEIGHT)
    throw std::invalid_argument("relation residual weight out of bounds");
}
inline int eval_cp(const Features& x, const Weights& w, bool black_stm) {
  // Valid feature/weight bounds prove int32 sufficient; use int64 even for
  // direct reference-function calls on arbitrary int16 arrays.
  // Division truncates toward zero (as C++ NNUE).
  std::int64_t sum=0;
  for (int i=0;i<FEATURES;++i) sum += std::int64_t(x[i])*w[i];
  const int cp = int(std::clamp(sum/RES_Q,-std::int64_t(MAX_RESIDUAL_CP),std::int64_t(MAX_RESIDUAL_CP)));
  return black_stm ? -cp : cp;
}

class Cache {
  struct Entry { Board white=0, black=0; Features features{}; bool valid=false; };
  static constexpr std::size_t N=16;
  std::array<Entry,N> entries_{};
  static Board mix(Board x) {
    // Mapped collisions are safe because BOTH complete bitboards must match.
    x ^= x >> 30; x *= UINT64_C(0xbf58476d1ce4e5b9);
    x ^= x >> 27; x *= UINT64_C(0x94d049bb133111eb);
    return x ^ (x >> 31);
  }
public:
  std::uint64_t hit=0, miss=0, replacement=0;
  const Features& get(Board w, Board b) {
    const auto i = std::size_t(mix(w)^std::rotl(mix(b),17))&(N-1);
    auto& e=entries_[i];
    if (e.valid && w==e.white && b==e.black) { ++hit; return e.features; }
    // Compute before modifying existing entry, so malformed input fails closed.
    auto x = signed_white(w,b);
    ++miss; replacement+=e.valid;
    e={w,b,x,true};
    return e.features;
  }
};
class Head {
  const Weights weights_;
  const bool enabled_;
  Cache cache_{};
public:
  explicit Head(Weights w={}, bool enabled=false):weights_(w),enabled_(enabled) { validate_weights(weights_); }
  int eval(Board white, Board black, bool black_stm) {
    if (!enabled_) return 0; // Default-off: no relation computation, no cache access.
    return eval_cp(cache_.get(white,black),weights_,black_stm);
  }
  const Cache& cache() const { return cache_; }
};
} // namespace bt::research_pawn_relation
