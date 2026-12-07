#pragma once
// Deterministic random networks for tests/benchmarks. These are NOT trained and carry no strength; they only
// exercise the file format, the incremental updates and the kernels.
#include <cstdint>
#include <cstring>
#include "nnue.hpp"

namespace bt::testutil {
struct Rng {
  std::uint64_t s;
  explicit Rng(std::uint64_t seed) : s(seed * 0x9E3779B97F4A7C15ULL + 1) {}
  std::uint64_t next() { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
  int range(int lo, int hi) { return lo + int(next() % std::uint64_t(hi - lo + 1)); }  // inclusive
};

// mode 0: moderate weights; mode 1: contract-maximum magnitudes (stress for overflow behaviour).
inline nnue::Network make_network(int hidden, std::uint64_t seed, int mode = 0) {
  using namespace nnue;
  Rng r(seed);
  Network n;
  n.hidden = hidden;
  n.l0w = aligned_array<std::int16_t>(std::size_t(NUM_FEATURES) * hidden);
  n.l0b = aligned_array<std::int16_t>(hidden);
  n.l1w = aligned_array<std::int16_t>(std::size_t(BUCKETS) * 2 * hidden);
  n.l1b = aligned_array<std::int32_t>(BUCKETS);
  const int w0 = mode == 0 ? 120 : 505, b0 = mode == 0 ? 120 : 505, w1 = mode == 0 ? 90 : 128;
  for (std::size_t i = 0; i < std::size_t(NUM_FEATURES) * hidden; ++i)
    n.l0w[i] = std::int16_t(mode == 0 ? r.range(-w0, w0) : (r.next() & 1 ? w0 : -w0));
  for (int i = 0; i < hidden; ++i) n.l0b[i] = std::int16_t(mode == 0 ? r.range(-b0, b0) : 255);
  for (std::size_t i = 0; i < std::size_t(BUCKETS) * 2 * hidden; ++i)
    n.l1w[i] = std::int16_t(mode == 0 ? r.range(-w1, w1) : w1);
  for (int k = 0; k < BUCKETS; ++k) n.l1b[k] = mode == 0 ? r.range(-3000000, 3000000) : -2000000000;
  for (auto& b : n.provenance) b = std::uint8_t(r.next());
  return n;
}
}  // namespace bt::testutil
