#include <cstdio>
#include <climits>
#include <string>
#include "movegen.hpp"
using namespace bt;
static int fails = 0;
struct Case { const char* name; const char* fen; int depth; std::uint64_t nodes; };
int main() {
  const Case cases[] = {
      {"startpos", Position::START_FEN, 1, 20}, {"startpos", Position::START_FEN, 2, 400},
      {"startpos", Position::START_FEN, 3, 8902}, {"startpos", Position::START_FEN, 4, 197281},
      {"startpos", Position::START_FEN, 5, 4865609},
      {"kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 1, 48},
      {"kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 2, 2039},
      {"kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862},
      {"kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 4, 4085603},
      {"pos3 (en passant, pins)", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 5, 674624},
      {"pos4 (promotions)", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 4, 422333},
      {"pos4 mirrored", "r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1", 4, 422333},
      {"pos5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 4, 2103487},
      {"pos6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 4, 3894594},
  };
  for (auto& c : cases) {
    Position p;
    if (!p.set_fen(c.fen)) { std::printf("FAIL %s: bad FEN\n", c.name); ++fails; continue; }
    std::string before = p.fen();
    std::uint64_t n = perft(p, c.depth);
    bool ok = n == c.nodes && p.fen() == before;  // also checks make/unmake round trip
    std::printf("%s %-26s depth %d: %llu (expected %llu)\n", ok ? "ok  " : "FAIL", c.name, c.depth,
                (unsigned long long)n, (unsigned long long)c.nodes);
    if (!ok) ++fails;
  }
  // FEN round trip
  for (const char* f : {Position::START_FEN, "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
                        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 b - - 3 17"}) {
    Position p; p.set_fen(f);
    if (p.fen() != f) { std::printf("FAIL FEN round-trip: %s\n", f); ++fails; }
  }
  Position bad;
  const char* invalid[] = {
      "garbage",
      "8/8/8/8/8/8/8/8 w - - 0 1",
      "7k/8/8/8/8/8/8/K6Q w - - 0 1",
      "4k3/8/8/4P3/8/8/8/4K3 w - d6 0 1",
      "4k3/8/8/3pP3/8/8/8/4K3 w - d3 0 1",
      "4k3/8/3N4/3pP3/8/8/8/4K3 w - d6 0 1",
      "4k3/3n4/8/3pP3/8/8/8/4K3 w - d6 0 1",
      "4k3/4Q3/8/8/8/8/8/4K3 w - - 0 1",
      "8/8/8/8/8/8/4k3/4K3 w - - 0 1",
      "4k3/8/8/8/8/8/8/4K3 w - - -1 1",
      "4k3/8/8/8/8/8/8/4K3 w - - 0 0",
      "4k3/8/8/8/8/8/8/4K3 w - - 0 nonsense",
  };
  for (const char* fen : invalid) {
    if (bad.set_fen(fen) || bad.fen() != Position::START_FEN) {
      std::printf("FAIL: invalid FEN accepted or modified position: %s\n", fen);
      ++fails;
    }
  }
  Position limit;
  const std::string counters = std::to_string(INT_MAX);
  const std::string limit_fen = "4k3/8/8/8/8/8/8/4K3 b - - " + counters + " " + counters;
  if (!limit.set_fen(limit_fen) || perft(limit, 0) != 1 || perft(limit, 2) != 25 ||
      limit.fen() != limit_fen || limit.key() != limit.compute_key()) {
    std::printf("FAIL: upper counter limit or perft at depth 0\n");
    ++fails;
  }
  std::printf(fails ? "%d FAILED\n" : "all passed\n", fails);
  return fails ? 1 : 0;
}
