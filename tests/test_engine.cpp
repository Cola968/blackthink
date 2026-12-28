// Randomised consistency tests of the position, move generation, evaluation and search core. usage: test_engine [net.bnn]
#include <cstdio>
#include <cstdlib>
#include <random>
#include "../src/search.hpp"
using namespace bt;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { if (++fails < 20) { std::printf("FAIL %s: ", #c); std::printf(__VA_ARGS__); std::puts(""); } } } while (0)

int main(int argc, char** argv) {
  std::mt19937_64 rng(7);
  std::shared_ptr<const nnue::Network> net;
  if (argc > 1) { std::string err; net = nnue::load_file(argv[1], err); CHECK(net, "%s", err.c_str()); }
  const char* starts[] = {Position::START_FEN, "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
                          "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", "n1n5/PPPk4/8/8/8/8/4Kppp/5N1N b - - 0 1"};
  long positions = 0;
  Evaluator ev;
  if (net) ev.set_network(net);
  for (int g = 0; g < 1500; ++g) {
    Position p;
    p.set_fen(starts[g % 5]);
    ev.reset(p);
    for (int ply = 0; ply < 120; ++ply) {
      MoveList all, t, q;
      generate_legal(p, all);
      if (!all.n || p.halfmove >= 100) break;
      ++positions;
      generate_legal_tactical(p, t);
      generate_legal_quiet(p, q);
      CHECK(t.n + q.n == all.n, "%s", p.fen().c_str());
      CHECK(has_legal_move(p), "%s", p.fen().c_str());
      const auto ci = p.check_info();
      for (Move m : all) {
        CHECK(p.legal_after(m), "%s %s", p.fen().c_str(), m.str().c_str());
        const bool c = p.gives_check(m, ci);
        CHECK(c == p.gives_check(m), "%s %s", p.fen().c_str(), m.str().c_str());
        Undo u; const U64 k = p.key(), pk = p.pawn_key(), mk = p.minor_key(), nw = p.nonpawn_key(WHITE), nb = p.nonpawn_key(BLACK);
        p.make(m, u);
        CHECK(c == p.in_check(), "%s", p.fen().c_str());
        CHECK(p.key() == p.compute_key(), "key");
        p.unmake(m, u);
        CHECK(k == p.key() && pk == p.pawn_key() && mk == p.minor_key() && nw == p.nonpawn_key(WHITE) && nb == p.nonpawn_key(BLACK), "undo keys");
      }
      if (!p.in_check() && ply % 8 == 0)
        for (int v = 0; v < 65536; ++v) {
          Move m; m.v = std::uint16_t(v);
          bool in = false;
          for (Move x : all) in |= x == m;
          CHECK(in == is_legal(p, m), "%s %s flags %d", p.fen().c_str(), m.str().c_str(), m.flags());
        }
      const Move m = all.m[rng() % std::uint64_t(all.n)];
      Undo u;
      ev.push(p, m);
      p.make(m, u);
      if (net && ev.depth() > 200) ev.reset(p);
      if (net && rng() % 3 == 0) CHECK(ev.top_matches_refresh(p), "accumulator %s", p.fen().c_str());
    }
  }
  struct Case { const char* fen; int depth; const char* best; int mate; };
  const Case cases[] = {{"6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", 5, "d1d8", 1}, {"r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4", 5, "h5f7", 1},
                        {"kbK5/pp6/1P6/8/8/8/8/R7 w - - 0 1", 45, "a1a6", 2}, {"8/8/8/8/8/5k2/8/5K1q w - - 0 1", 3, "", 0}};
  for (const auto& c : cases) {
    Position p;
    if (!p.set_fen(c.fen)) continue;
    Search s(8);
    if (net) s.ev_.set_network(net);
    Limits l; l.depth = c.depth;
    const auto r = s.run(p, {}, l);
    if (c.mate) CHECK(r.best.str() == c.best && r.score == VALUE_MATE - (2 * c.mate - 1), "%s got %s score %d", c.fen, r.best.str().c_str(), r.score);
  }
  {  // stalemate and bare material are draws
    Position p; p.set_fen("7k/8/6KP/8/8/8/8/8 b - - 0 1");
    Search s(8); Limits l; l.depth = 10;
    if (net) s.ev_.set_network(net);
    s.run(p, {}, l);
    p.set_fen("8/8/8/4k3/8/4K3/8/7N w - - 0 1");
    CHECK(s.run(p, {}, l).score == 0, "KNK");
  }
  std::printf("%ld positions, %d failures\n", positions, fails);
  return fails ? 1 : 0;
}
