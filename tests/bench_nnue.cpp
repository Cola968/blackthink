// Inference speed micro-benchmark (not a pass/fail test): ns per call of the NNUE kernels, scalar vs AVX2.
// Uses random untrained networks; speed does not depend on the weights' values.
#include <chrono>
#include <cstdio>
#include <vector>
#include "evaluator.hpp"
#include "movegen.hpp"
#include "nnue_testutil.hpp"
using namespace bt;
using Clock = std::chrono::steady_clock;

template <class F> static double ns_per_call(F f, long iters) {
  auto t0 = Clock::now();
  for (long i = 0; i < iters; ++i) f(i);
  return std::chrono::duration<double, std::nano>(Clock::now() - t0).count() / double(iters);
}

int main() {
  std::printf("AVX2 supported: %s\n", nnue::avx2_supported() ? "yes" : "no");
  for (int H : {64, 128, 256, 512, 768, 1024}) {
    auto net = testutil::make_network(H, 5);
    std::vector<std::int16_t> a(H), b(H), c(H);
    for (int i = 0; i < H; ++i) { a[i] = std::int16_t((i * 37) % 600 - 100); b[i] = std::int16_t((i * 91) % 700 - 50); }
    volatile int sink = 0;
    nnue::FeatureDelta d; d.n_sub = 2; d.n_add = 1; d.sub[0] = 11; d.sub[1] = 400; d.add[0] = 300;
    int feats[32]; for (int i = 0; i < 32; ++i) feats[i] = i * 23;
    const long N = 400000;
    double es = ns_per_call([&](long i) { sink = nnue::evaluate_scalar(net, a.data(), b.data(), int(i & 7)); }, N);
    double ev = ns_per_call([&](long i) { sink = nnue::evaluate_avx2(net, a.data(), b.data(), int(i & 7)); }, N);
    double us = ns_per_call([&](long) { nnue::update_scalar(net, c.data(), a.data(), d); sink = c[0]; }, N);
    double uv = ns_per_call([&](long) { nnue::update_avx2(net, c.data(), a.data(), d); sink = c[0]; }, N);
    double rs = ns_per_call([&](long) { nnue::refresh_scalar(net, c.data(), feats, 32); sink = c[0]; }, N / 10);
    double rv = ns_per_call([&](long) { nnue::refresh_avx2(net, c.data(), feats, 32); sink = c[0]; }, N / 10);
    std::printf("H=%3d  evaluate: scalar %7.1f ns, avx2 %7.1f ns (x%.1f) | update(2 sub,1 add) x2 perspectives: scalar %7.1f ns, avx2 %7.1f ns (x%.1f) | refresh(32): scalar %8.1f ns, avx2 %8.1f ns (x%.1f)\n",
                H, es, ev, es / ev, 2 * us, 2 * uv, us / uv, rs, rv, rs / rv);
  }
  return 0;
}
