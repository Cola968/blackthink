from pathlib import Path
p=Path('src/nnue.cpp');s=p.read_text()
a='__attribute__((target("avx2,fma,popcnt"))) static int evaluate_deep(const Network& net, const std::int16_t* stm, const std::int16_t* nstm, int bucket)'
b='template<int Mode = 0> __attribute__((target("avx2,fma,popcnt"))) static int evaluate_deep(const Network& net, const std::int16_t* stm, const std::int16_t* nstm, int bucket, const std::int16_t* ts = nullptr, const std::int16_t* tn = nullptr)'
assert s.count(a)==1;s=s.replace(a,b)
a='''    std::uint8_t* out = x + side * half;
    for (int i = 0; i < half; i += 32) {
      auto prod = [&](int o) {
        const __m256i u = _mm256_min_epi16(_mm256_max_epi16(_mm256_load_si256(reinterpret_cast<const __m256i*>(a + o)), zero), qa);
        const __m256i v = _mm256_min_epi16(_mm256_load_si256(reinterpret_cast<const __m256i*>(a + half + o)), qa);'''
b='''    std::uint8_t* out = x + side * half;
    const auto* t = side ? tn : ts;
    for (int i = 0; i < half; i += 32) {
      auto prod = [&](int o) {
        __m256i lo = _mm256_load_si256(reinterpret_cast<const __m256i*>(a + o));
        __m256i hi = _mm256_load_si256(reinterpret_cast<const __m256i*>(a + half + o));
        if constexpr (Mode == 1 || Mode == 2) lo = _mm256_add_epi16(lo, _mm256_load_si256(reinterpret_cast<const __m256i*>(t + o)));
        if constexpr (Mode == 2) hi = _mm256_add_epi16(hi, _mm256_load_si256(reinterpret_cast<const __m256i*>(t + half + o)));
        if constexpr (Mode == 3) {
          if (o < net.thr_width) lo = _mm256_add_epi16(lo, _mm256_load_si256(reinterpret_cast<const __m256i*>(t + o)));
          if (half + o < net.thr_width) hi = _mm256_add_epi16(hi, _mm256_load_si256(reinterpret_cast<const __m256i*>(t + half + o)));
        }
        const __m256i u = _mm256_min_epi16(_mm256_max_epi16(lo, zero), qa);
        const __m256i v = _mm256_min_epi16(hi, qa);'''
assert s.count(a)==1;s=s.replace(a,b)
a='int threat_features(const Position& pos'
b='''int evaluate_fused(const Network& n, const std::int16_t* s, const std::int16_t* o, int b, const std::int16_t* ts, const std::int16_t* to) {
  if (n.thr_width == n.hidden / 2) return evaluate_deep<1>(n, s, o, b, ts, to);
  if (n.thr_width == n.hidden) return evaluate_deep<2>(n, s, o, b, ts, to);
  return evaluate_deep<3>(n, s, o, b, ts, to);
}
int threat_features(const Position& pos'''
assert s.count(a)==1;s=s.replace(a,b);p.write_text(s)
p=Path('src/nnue.hpp');s=p.read_text();a='int threat_features(';assert s.count(a)==1;s=s.replace(a,'int evaluate_fused(const Network&, const std::int16_t*, const std::int16_t*, int, const std::int16_t*, const std::int16_t*);\n'+a);p.write_text(s)
p=Path('src/evaluator.cpp');s=p.read_text();a='    alignas(64) std::int16_t sum[2][nnue::MAX_HIDDEN];';b='''    static const bool fused = std::getenv("BT_A5_FUSED") != nullptr;
    if (fused) return nnue::evaluate_fused(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme), acc(top_, stm), acc(top_, stm ^ 1));
'''+a
assert s.count(a)==1;s=s.replace(a,b);s='#include <cstdlib>\n'+s;p.write_text(s)
