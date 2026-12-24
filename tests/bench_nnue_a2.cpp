// BT-A2 benchmark (not pass/fail): search NPS with BT-A1 and the exactly widened BT-A2 net (same function, hence the SAME search tree and node count), with and
// without Finny tables, H = 128/256/512; kernel timings of a king-bucket refresh. Random untrained weights: speed does not depend on their values.
#include <chrono>
#include <cstdio>
#include <cstring>
#include <vector>
#include "evaluator.hpp"
#include "nnue_testutil.hpp"
#include "search.hpp"
using namespace bt;
using Clock = std::chrono::steady_clock;

static std::shared_ptr<const nnue::Network> widen(const nnue::Network& a1) {
  auto n = std::make_shared<nnue::Network>();
  n->hidden = a1.hidden; n->arch = 2; n->num_features = nnue::NUM_FEATURES_KB; n->bucket_scheme = 0;
  const std::size_t row = std::size_t(nnue::NUM_FEATURES) * a1.hidden;
  n->l0w = nnue::aligned_array<std::int16_t>(row * nnue::KING_BUCKETS);
  for (int b = 0; b < nnue::KING_BUCKETS; ++b) std::memcpy(n->l0w.get() + b * row, a1.l0w.get(), row * 2);
  n->l0b = nnue::aligned_array<std::int16_t>(a1.hidden); std::memcpy(n->l0b.get(), a1.l0b.get(), std::size_t(a1.hidden) * 2);
  n->l1w = nnue::aligned_array<std::int16_t>(std::size_t(nnue::BUCKETS) * 2 * a1.hidden); std::memcpy(n->l1w.get(), a1.l1w.get(), std::size_t(nnue::BUCKETS) * 2 * a1.hidden * 2);
  n->l1b = nnue::aligned_array<std::int32_t>(nnue::BUCKETS); std::memcpy(n->l1b.get(), a1.l1b.get(), nnue::BUCKETS * 4);
  return n;
}

struct Result { std::uint64_t nodes = 0; double ms = 0; long refreshes = 0, hits = 0; };

static Result run(std::shared_ptr<const nnue::Network> net, int depth) {
  static const char* FENS[] = {Position::START_FEN, "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
      "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
      "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1"};
  Result r;
  auto t0 = Clock::now();
  for (const char* f : FENS) {
    Position p; p.set_fen(f);
    Search s; s.ev_.set_network(net);
    Limits lim; lim.depth = depth;
    r.nodes += s.run(p, {}, lim).nodes;
    r.refreshes += s.ev_.refreshes(); r.hits += s.ev_.finny_hits();
  }
  r.ms = std::chrono::duration<double, std::milli>(Clock::now() - t0).count();
  return r;
}

int main(int argc, char** argv) {
  const int depth = argc > 1 ? std::atoi(argv[1]) : 7;
  std::printf("AVX2: %s, search depth %d, 6 positions, 1 thread; A2 nets are exact widenings of the A1 nets (same tree)\n", nnue::avx2_supported() ? "yes" : "no", depth);
  std::printf("%-5s %-26s %10s %9s %9s %12s %10s\n", "H", "net", "nodes", "ms", "kNPS", "refresh/knode", "finny-hit");
  for (int H : {128, 256, 512}) {
    auto a1 = std::make_shared<nnue::Network>(testutil::make_network(H, 5));
    auto a2 = widen(*a1);
    run(a1, 5); // warm up
    struct Row { const char* name; std::shared_ptr<const nnue::Network> net; bool finny; } rows[] = {
        {"A1 (768)", a1, true}, {"A2 + Finny", a2, true}, {"A2 without Finny", a2, false}};
    for (auto& row : rows) {
      Evaluator::set_finny(row.finny);
      double best = 0; Result keep;
      for (int rep = 0; rep < 3; ++rep) {  // best of 3 (machine noise)
        Result r = run(row.net, depth);
        const double knps = r.nodes / r.ms;
        if (knps > best) { best = knps; keep = r; }
      }
      std::printf("%-5d %-26s %10llu %9.0f %9.1f %12.2f %9.0f%%\n", H, row.name, (unsigned long long)keep.nodes, keep.ms, best,
                  keep.nodes ? 1000.0 * keep.refreshes / keep.nodes : 0.0, keep.refreshes ? 100.0 * keep.hits / keep.refreshes : 0.0);
    }
    Evaluator::set_finny(true);
  }
  return 0;
}
