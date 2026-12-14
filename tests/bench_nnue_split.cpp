// N6 NNUE cost split benchmark (not pass/fail). Separates pure NNUE inference cost from search cost:
//   A. kernel cost with HOT rows (same feature rows every call) vs COLD rows (random rows of the full 8x768 king-bucket table;
//      H=512 table = 6.3 MB > L2) - the existing bench_nnue only measures the hot case;
//   B. perft-style tree walk (no search heuristics) in three modes: M0 make/unmake only, M1 + Evaluator push/pop,
//      M2 + evaluate at every node -> ns/node of accumulator updates and of evaluate;
//   C. optional real search (depth N) with Evaluator counters: pushes per evaluate (potential of lazy accumulator updates).
// Random untrained weights; speed does not depend on weight values. Needs an exclusive CPU slot for reproducible numbers.
// usage: bench_nnue_split [H=512] [perft_depth=5] [search_depth=0] [reps=5]
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include "evaluator.hpp"
#include "movegen.hpp"
#include "nnue_testutil.hpp"
#include "search.hpp"
using namespace bt;
using Clock = std::chrono::steady_clock;

static std::shared_ptr<const nnue::Network> make_a2(int H, std::uint64_t seed) {
  testutil::Rng r(seed);
  auto n = std::make_shared<nnue::Network>();
  n->hidden = H; n->arch = 2; n->num_features = nnue::NUM_FEATURES_KB; n->bucket_scheme = 1;
  n->l0w = nnue::aligned_array<std::int16_t>(std::size_t(nnue::NUM_FEATURES_KB) * H);
  n->l0b = nnue::aligned_array<std::int16_t>(H);
  n->l1w = nnue::aligned_array<std::int16_t>(std::size_t(nnue::BUCKETS) * 2 * H);
  n->l1b = nnue::aligned_array<std::int32_t>(nnue::BUCKETS);
  for (std::size_t i = 0; i < std::size_t(nnue::NUM_FEATURES_KB) * H; ++i) n->l0w[i] = std::int16_t(r.range(-120, 120));
  for (int i = 0; i < H; ++i) n->l0b[i] = std::int16_t(r.range(-120, 120));
  for (std::size_t i = 0; i < std::size_t(nnue::BUCKETS) * 2 * H; ++i) n->l1w[i] = std::int16_t(r.range(-90, 90));
  for (int k = 0; k < nnue::BUCKETS; ++k) n->l1b[k] = r.range(-3000000, 3000000);
  return n;
}

template <class F> static double best_ns(F f, long iters, int reps) {
  double best = 1e30;
  for (int rep = 0; rep < reps; ++rep) {
    auto t0 = Clock::now();
    for (long i = 0; i < iters; ++i) f(i);
    best = std::min(best, std::chrono::duration<double, std::nano>(Clock::now() - t0).count() / double(iters));
  }
  return best;
}

enum Mode { M0, M1, M2 };
static unsigned long long walk(Position& pos, Evaluator& ev, int depth, Mode mode, volatile int& sink) {
  if (depth == 0) { if (mode == M2) sink = ev.evaluate(pos); return 1; }
  MoveList l; generate_legal(pos, l);
  unsigned long long n = 0;
  for (Move m : l) {
    Undo u;
    if (mode != M0) ev.push(pos, m);
    pos.make(m, u);
    n += walk(pos, ev, depth - 1, mode, sink);
    pos.unmake(m, u);
    if (mode != M0) ev.pop();
  }
  return n;
}

int main(int argc, char** argv) {
  const int H = argc > 1 ? std::atoi(argv[1]) : 512, pd = argc > 2 ? std::atoi(argv[2]) : 5, sd = argc > 3 ? std::atoi(argv[3]) : 0,
            reps = argc > 4 ? std::atoi(argv[4]) : 5;
  auto net = make_a2(H, 5);
  std::printf("H=%d AVX2=%s perft_depth=%d search_depth=%d reps=%d table=%.1f MB\n", H, nnue::avx2_supported() ? "yes" : "no", pd, sd, reps,
              double(nnue::NUM_FEATURES_KB) * H * 2 / 1e6);
  volatile int sink = 0;
  // ---- A. kernels, hot vs cold rows
  {
    std::vector<std::int16_t> a(H), c(H);
    for (int i = 0; i < H; ++i) a[i] = std::int16_t((i * 37) % 600 - 100);
    std::vector<nnue::FeatureDelta> cold(1 << 14);
    testutil::Rng r(9);
    for (auto& d : cold) { d.n_sub = 2; d.n_add = 1; d.sub[0] = r.range(0, nnue::NUM_FEATURES_KB - 1); d.sub[1] = r.range(0, nnue::NUM_FEATURES_KB - 1); d.add[0] = r.range(0, nnue::NUM_FEATURES_KB - 1); }
    nnue::FeatureDelta hot = cold[0];
    const long N = 400000;
    std::printf("A. update(2 sub,1 add), one perspective: hot rows %.1f ns, cold random rows %.1f ns\n",
                best_ns([&](long) { nnue::update(*net, c.data(), a.data(), hot); sink = c[0]; }, N, reps),
                best_ns([&](long i) { nnue::update(*net, c.data(), a.data(), cold[std::size_t(i) & (cold.size() - 1)]); sink = c[0]; }, N, reps));
    std::printf("A. evaluate (acc hot, l1w bucket varies): %.1f ns\n",
                best_ns([&](long i) { sink = nnue::evaluate(*net, a.data(), c.data(), int(i & 7)); }, N, reps));
  }
  // ---- B. tree walk
  {
    static const char* FENS[] = {Position::START_FEN, "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"};
    double ns[3] = {0, 0, 0}; unsigned long long nodes = 0;
    for (Mode mode : {M0, M1, M2}) {
      double best = 1e30;
      for (int rep = 0; rep < reps; ++rep) {
        auto t0 = Clock::now(); unsigned long long tot = 0;
        for (const char* f : FENS) {
          Position p; p.set_fen(f); Evaluator ev; ev.set_network(net); ev.reset(p);
          tot += walk(p, ev, pd, mode, sink);
        }
        const double t = std::chrono::duration<double, std::nano>(Clock::now() - t0).count();
        best = std::min(best, t / double(tot)); nodes = tot;
      }
      ns[mode] = best;
    }
    std::printf("B. perft walk, %llu leaves: M0 make/unmake+movegen %.1f ns/leaf | M1 +push/pop %.1f (updates %.1f ns/node) | M2 +evaluate %.1f (evaluate %.1f ns/node)\n",
                nodes, ns[0], ns[1], ns[1] - ns[0], ns[2], ns[2] - ns[1]);
  }
  // ---- C. real search with counters
  if (sd > 0) {
    static const char* FENS[] = {Position::START_FEN, "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"};
    unsigned long long nodes = 0; double ms = 0; long refr = 0, hits = 0;
    for (const char* f : FENS) {
      Position p; p.set_fen(f); Search s; s.ev_.set_network(net); Limits lim; lim.depth = sd;
      auto t0 = Clock::now(); nodes += s.run(p, {}, lim).nodes; ms += std::chrono::duration<double, std::milli>(Clock::now() - t0).count();
      refr += s.ev_.refreshes(); hits += s.ev_.finny_hits();
    }
    std::printf("C. search depth %d: %llu nodes, %.0f ms, %.1f kNPS, king refreshes/knode %.2f, finny hit %.0f%%\n", sd, nodes, ms, nodes / ms,
                1000.0 * refr / double(nodes), refr ? 100.0 * hits / refr : 0.0);
  }
  return 0;
}
