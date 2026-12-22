#include "pairwise_multiply.hpp"
#include <array>
#include <cstdint>
#include <cstdio>
#include <vector>
using namespace bt::research;
int main() {
  int failures = 0;
  auto check = [&](bool ok, const char* text) { if (!ok) { ++failures; std::printf("FAIL: %s\n", text); } };
  constexpr std::int16_t edge[] = {-32768, -1, 0, 1, 127, 128, 254, 255, 256, 32767};
  for (std::size_t n : std::array<std::size_t, 9>{0,1,15,16,17,512,768,1024,1536}) {
    std::vector<std::int16_t> a(n), b(n), scalar(n), vector(n, -1);
    std::uint64_t rng = 0x243f6a8885a308d3ULL + n;
    for (std::size_t i = 0; i < n; ++i) {
      rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
      a[i] = edge[i % (sizeof(edge) / sizeof(edge[0]))];
      b[i] = i < sizeof(edge) / sizeof(edge[0]) ? edge[i] : std::int16_t(rng >> 48);
    }
    pairwise_multiply_scalar(a.data(), b.data(), scalar.data(), n);
    if (n >= sizeof(edge) / sizeof(edge[0])) {
      check(scalar[0] == 0 && scalar[4] == 63 && scalar[7] == 254 && scalar[8] == 254,
            "scalar reference covers clamp and maximum-product boundaries");
    }
    if (pairwise_multiply_avx2_supported()) {
      check(pairwise_multiply_avx2(a.data(), b.data(), vector.data(), n), "AVX2 path reports execution");
      check(vector == scalar, "AVX2 equals scalar on edge and fixed-seed inputs");
    }
    for (std::int16_t x : scalar) check(x >= 0 && x <= 254, "pair output remains within quantized range");
  }
  std::printf(failures ? "%d pairwise checks failed\n" : "all pairwise checks passed\n", failures);
  return failures ? 1 : 0;
}
