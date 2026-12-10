#include <cstdio>
#include <climits>
#include <cstdlib>
#include <string>
#include "movegen.hpp"
using namespace bt;
static int fails = 0;
struct Case { const char* name; const char* fen; int depth; std::uint64_t nodes; };
// Independent, piece-centric attack oracle (no precomputed rays or bit scans).
static bool reference_attack(const Position& p, int target, Color by) {
  for (int from = 0; from < 64; ++from) {
    const int piece = p.piece_on(from);
    if (piece == NO_PIECE || color_of(piece) != by || from == target) continue;
    int dx = target % 8 - from % 8, dy = target / 8 - from / 8;
    int ax = std::abs(dx), ay = std::abs(dy);
    switch (type_of(piece)) {
      case PAWN: if (ax == 1 && dy == (by == WHITE ? 1 : -1)) return true; continue;
      case KNIGHT: if (ax * ay == 2) return true; continue;
      case KING: if (ax <= 1 && ay <= 1) return true; continue;
      case BISHOP: if (ax != ay) continue; break;
      case ROOK: if (dx != 0 && dy != 0) continue; break;
      case QUEEN: if (dx != 0 && dy != 0 && ax != ay) continue; break;
      default: continue;
    }
    const int step = (dx > 0) - (dx < 0) + 8 * ((dy > 0) - (dy < 0));
    int sq = from + step;
    while (sq != target && p.piece_on(sq) == NO_PIECE) sq += step;
    if (sq == target) return true;
  }
  return false;
}
static bool compare_attacks(const Position& p, std::uint64_t& comparisons) {
  for (Color c : {WHITE, BLACK}) for (int sq = 0; sq < 64; ++sq) {
    ++comparisons;
    if (p.attacked(sq, c) != reference_attack(p, sq, c)) {
      std::printf("FAIL attack square %d colour %d FEN %s\n", sq, c, p.fen().c_str());
      return false;
    }
  }
  return true;
}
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
  std::uint64_t comparisons = 0;
  std::uint64_t rng = 0x4c3b2a1ULL;
  for (const auto& c : cases) {
    Position p;
    if (!p.set_fen(c.fen)) { ++fails; continue; }
    if (!compare_attacks(p, comparisons)) ++fails;
    MoveList moves; generate_legal(p, moves);
    for (Move m : moves) {
      Undo u; p.make(m, u);
      if (!compare_attacks(p, comparisons)) ++fails;
      p.unmake(m, u);
      if (!compare_attacks(p, comparisons)) ++fails;
    }
  }
  for (int game = 0; game < 32; ++game) {
    Position p;
    for (int ply = 0; ply < 120; ++ply) {
      if (!compare_attacks(p, comparisons)) { ++fails; break; }
      MoveList moves; generate_legal(p, moves);
      if (!moves.n) break;
      rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
      Undo u; p.make(moves.m[rng % moves.n], u);
    }
  }
  std::printf("Attack oracle: %llu square/colour comparisons\n", (unsigned long long)comparisons);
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
