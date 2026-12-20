// Independent exhaustive check: Position::gives_check(m) == (make; in_check; unmake) for every legal move of a perft-style tree, FEN/hash unchanged.
#include <cstdio>
#include <string>
#include "movegen.hpp"
using namespace bt;
static unsigned long long moves = 0, checks = 0, ep = 0, castles = 0, promos = 0, bad = 0;
static void walk(Position& p, int d) {
  MoveList ml; generate_legal(p, ml);
  for (Move m : ml) {
    const std::string fen = p.fen(); const bool g = p.gives_check(m); const std::string fen2 = p.fen();
    Undo u; p.make(m, u); const bool c = p.in_check(); if (d > 1) walk(p, d - 1); p.unmake(m, u);
    ++moves; checks += c; ep += m.flags() == EP_CAPTURE; castles += (m.flags() == KING_CASTLE || m.flags() == QUEEN_CASTLE); promos += m.is_promo();
    if (g != c || fen != fen2 || fen != p.fen()) { ++bad; if (bad < 10) std::printf("MISMATCH %s move %d->%d fast=%d ref=%d\n", fen.c_str(), m.from(), m.to(), g, c); }
  }
}
int main() {
  struct C { const char* fen; int d; } cs[] = {{Position::START_FEN, 5}, {"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 4}, {"8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 5},
    {"r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 4}, {"r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1", 4}, {"rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 4},
    {"r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 4}, {"4k3/8/8/3pP3/8/8/8/R3K2R w KQ d6 0 1", 5}};
  for (auto& c : cs) { Position p; if (!p.set_fen(c.fen)) { std::printf("bad fen\n"); return 2; } walk(p, c.d); }
  std::printf("moves %llu checks %llu ep %llu castles %llu promos %llu mismatches %llu\n", moves, checks, ep, castles, promos, bad); return bad ? 1 : 0;
}
