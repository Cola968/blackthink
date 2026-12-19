// N6 big-NNUE preparation tool (docs/V0.5/BIG-NNUE-PREPARATION-2026-12-19.md). Modes:
//   evalfens <net.bnn>          prints "<idx> <score> <scalar-score>" for 24 FENs (bit-identity before/after comparisons)
//   mknet <H> <out.bnn> [seed]  writes a RANDOM-weight BT-A1 net (speed/load smoke tests only; carries no strength)
//   bench <net.bnn>...          single-thread speed of eval over 1000 positions (random-weight nets prove nothing about Elo)
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>
#include <vector>
#include "evaluator.hpp"
#include "nnue_testutil.hpp"
#include "position.hpp"
using namespace bt;

static const char* FENS[] = {
  "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
  "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
  "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 2 2",
  "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
  "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
  "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
  "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
  "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
  "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
  "8/8/8/8/8/4k3/8/4K2R w K - 0 1",
  "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",
  "8/5pk1/6p1/8/8/6P1/5PK1/8 w - - 0 1",
  "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
  "2r3k1/pp3ppp/8/3q4/8/P2Q4/1P3PPP/2R3K1 b - - 0 1",
  "r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 w - - 0 7",
  "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3",
  "3r2k1/5pp1/7p/8/8/7P/5PP1/3R2K1 w - - 0 1",
  "8/8/4k3/3p4/3P4/4K3/8/8 w - - 0 1",
  "1k6/1p6/1P6/8/8/8/8/1K1R4 w - - 0 1",
  "r2q1rk1/pb1nbppp/1p2pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2Q1RK1 w - - 0 9",
  "5rk1/ppp2ppp/3b4/8/2B5/2P5/PP3PPP/4R1K1 b - - 0 1",
  "q5k1/5ppp/8/8/8/8/5PPP/Q5K1 w - - 0 1",
  "r1b1k2r/ppppqppp/2n2n2/2b1p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 6 5",
  "4r1k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1",
};
constexpr int NF = int(sizeof(FENS) / sizeof(FENS[0]));

static std::shared_ptr<const nnue::Network> load(const char* path) {
  std::string err;
  auto n = nnue::load_file(path, err);
  if (!n) { std::fprintf(stderr, "load failed: %s\n", err.c_str()); std::exit(2); }
  return n;
}

int main(int argc, char** argv) {
  const std::string mode = argc > 1 ? argv[1] : "";
  if (mode == "evalfens" && argc >= 3) {
    auto net = load(argv[2]);
    Evaluator ev; ev.set_network(net);
    for (int i = 0; i < NF; ++i) {
      Position pos; pos.set_fen(FENS[i]);
      ev.reset(pos);
      const int a = ev.evaluate(pos);
      nnue::set_simd_enabled(false); ev.reset(pos); const int b = ev.evaluate(pos); nnue::set_simd_enabled(true);
      std::printf("%d %d %d\n", i, a, b);
    }
    return 0;
  }
  if (mode == "mknet" && argc >= 4) {
    const int H = std::atoi(argv[2]);
    auto n = testutil::make_network(H, argc > 4 ? std::strtoull(argv[4], nullptr, 10) : 1);
    auto img = nnue::serialise(n);
    std::ofstream(argv[3], std::ios::binary).write(reinterpret_cast<const char*>(img.data()), std::streamsize(img.size()));
    std::string err;
    if (!nnue::load_memory(img.data(), img.size(), err)) { std::fprintf(stderr, "self-check failed: %s\n", err.c_str()); return 2; }
    std::printf("wrote %s: H=%d, %zu bytes\n", argv[3], H, img.size());
    return 0;
  }
  if (mode == "bench" && argc >= 3) {
    using Clock = std::chrono::steady_clock;
    std::vector<Position> ps(NF);
    for (int i = 0; i < NF; ++i) ps[i].set_fen(FENS[i]);
    for (int a = 2; a < argc; ++a) {
      auto net = load(argv[a]);
      Evaluator ev; ev.set_network(net);
      volatile int sink = 0;
      const int H = net->hidden;
      for (int rep = 0; rep < 3; ++rep) {  // rep 0 warm-up
        auto t0 = Clock::now();
        for (int i = 0; i < 1000; ++i) { ev.reset(ps[i % NF]); sink = ev.evaluate(ps[i % NF]); }
        const double full = std::chrono::duration<double, std::micro>(Clock::now() - t0).count() / 1000.0;
        std::vector<std::int16_t> p(2 * H, 3), c(2 * H);
        nnue::FeatureDelta d; d.n_sub = 1; d.n_add = 1; d.sub[0] = 11; d.add[0] = 300;
        t0 = Clock::now();
        for (int i = 0; i < 200000; ++i) {
          d.sub[0] = (i * 7) % 768; d.add[0] = (i * 13 + 5) % 768;
          nnue::update(*net, c.data(), p.data(), d); nnue::update(*net, c.data() + H, p.data() + H, d);
          sink = nnue::evaluate(*net, c.data(), c.data() + H, i & 7);
        }
        const double inc = std::chrono::duration<double, std::nano>(Clock::now() - t0).count() / 200000.0;
        if (rep) std::printf("H=%d rep%d: reset+eval %.2f us/pos (1000 pos), incremental update(x2)+eval %.1f ns/node\n", H, rep, full, inc);
      }
    }
    return 0;
  }
  std::fprintf(stderr, "usage: evalfens <net> | mknet <H> <out> [seed] | bench <net>...\n");
  return 1;
}
