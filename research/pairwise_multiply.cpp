#include "pairwise_multiply.hpp"
#include <algorithm>
#if defined(__GNUC__) && defined(__x86_64__)
#include <immintrin.h>
#define BT_PAIRWISE_HAS_AVX2 1
#define BT_PAIRWISE_TARGET_AVX2 __attribute__((target("avx2")))
#elif defined(__AVX2__)
#include <immintrin.h>
#define BT_PAIRWISE_HAS_AVX2 1
#define BT_PAIRWISE_TARGET_AVX2
#endif

namespace bt::research {
namespace {
inline std::int16_t pair_value(std::int16_t a, std::int16_t b) {
  const int x = std::clamp<int>(a, 0, 255), y = std::clamp<int>(b, 0, 255);
  return std::int16_t((x * y) >> 8);
}
#if defined(BT_PAIRWISE_HAS_AVX2)
BT_PAIRWISE_TARGET_AVX2 void avx2_body(const std::int16_t* a, const std::int16_t* b,
                                       std::int16_t* out, std::size_t n, std::size_t& i) {
  const __m256i zero = _mm256_setzero_si256();
  const __m256i hi = _mm256_set1_epi16(255);
  for (; i + 16 <= n; i += 16) {
    __m256i x = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(a + i));
    __m256i y = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(b + i));
    x = _mm256_min_epi16(_mm256_max_epi16(x, zero), hi);
    y = _mm256_min_epi16(_mm256_max_epi16(y, zero), hi);
    const __m256i product = _mm256_mullo_epi16(x, y);  // 255*255=65025 fits unsigned 16 bits
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(out + i), _mm256_srli_epi16(product, 8));
  }
}
#endif
}
void pairwise_multiply_scalar(const std::int16_t* a, const std::int16_t* b, std::int16_t* out, std::size_t n) {
  for (std::size_t i = 0; i < n; ++i) out[i] = pair_value(a[i], b[i]);
}
bool pairwise_multiply_avx2_supported() {
#if defined(__GNUC__) && defined(__x86_64__)
  return __builtin_cpu_supports("avx2");
#elif defined(__AVX2__)
  return true;  // compiled only in an explicitly AVX2-targeted translation unit
#else
  return false;
#endif
}
bool pairwise_multiply_avx2(const std::int16_t* a, const std::int16_t* b, std::int16_t* out, std::size_t n) {
#if defined(BT_PAIRWISE_HAS_AVX2)
  if (!pairwise_multiply_avx2_supported()) return false;
  std::size_t i = 0;
  avx2_body(a, b, out, n, i);
  for (; i < n; ++i) out[i] = pair_value(a[i], b[i]);
  return true;
#else
  (void)a; (void)b; (void)out; (void)n;
  return false;
#endif
}
}  // namespace bt::research
