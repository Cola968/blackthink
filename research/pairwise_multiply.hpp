#pragma once
#include <cstddef>
#include <cstdint>

namespace bt::research {
// Elementwise cross-perspective pair interaction: floor(clamp(a,0,255)*clamp(b,0,255)/256).
// Output is in [0,254]. This is a standalone research primitive, not wired into NNUE.
void pairwise_multiply_scalar(const std::int16_t* a, const std::int16_t* b, std::int16_t* out, std::size_t n);
bool pairwise_multiply_avx2_supported();
bool pairwise_multiply_avx2(const std::int16_t* a, const std::int16_t* b, std::int16_t* out, std::size_t n);
}  // namespace bt::research
