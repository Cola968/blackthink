// StagedPicker tests: (1) the picker yields exactly the legal move set (no loss, no duplicate, TT move once) in many positions
// incl. check evasions, promotions, en passant, castling; (2) depth-N search returns a legal move with the option on;
// (3) nodes-to-depth measurement (speed/ordering metric only, NOT strength). usage: test_staged_picker [net.bnn]
#include <algorithm>
#include <iostream>
#include <random>
#include <memory>
#include <string>
#include <vector>
#define private public
#include "search.hpp"
#undef private
#include "nnue.hpp"
#include "staged_picker.hpp"
using namespace bt;
static int fails = 0;
static const char* FENS[] = {
  Position::START_FEN,
  "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
  "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
  "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
  "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
  "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
  "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
  "4k3/8/8/8/8/8/4q3/4K2R w K - 0 1",
  "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1",
  "3k4/8/8/8/8/8/1p6/R3K2R w KQ - 0 1",
  "8/P6k/8/8/8/8/6p1/K7 w - - 0 1",
  "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3",
  "2r3k1/5ppp/8/8/8/8/1q3PPP/3R2K1 w - - 0 1",
  "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3",
  "k7/8/8/8/8/8/6pp/4K2R w K - 0 1",
  "6k1/8/8/2pP4/8/8/8/R3K2R w KQ c6 0 1",
  "8/8/8/8/k2Pp2Q/8/8/3K4 b - d3 0 1",
  "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
  "1k6/1b6/8/8/7R/8/8/4K2R b K - 0 1",
  "4k3/1P6/8/8/8/8/8/4K3 w - - 0 1",
  "r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1",
};
static std::string setstr(const std::vector<Move>& v) { std::vector<std::string> s; for (Move m : v) s.push_back(m.str()); std::sort(s.begin(), s.end()); std::string r; for (auto& x : s) r += x + " "; return r; }

static long checked = 0;
static void check_pos(Position& p, Search& s, std::mt19937& rng, int ply) {
  MoveList l; generate_legal(p, l);
  std::vector<Move> ref(l.begin(), l.end());
  s.pos_ = p;
  for (int trial = 0; trial < 3; ++trial) {
    MoveList w = l;
    Move first = trial == 0 || l.n == 0 ? Move() : l.m[rng() % l.n];
    if (trial == 2) first = Move(0, 0, 0);  // junk (not in list)
    s.killers_[ply][0] = l.n ? l.m[rng() % l.n] : Move();
    s.killers_[ply][1] = trial == 1 && l.n ? s.killers_[ply][0] : (l.n ? l.m[rng() % l.n] : Move());
    int sc[256]; StagedPicker pk(s, w, sc, first, ply);
    std::vector<Move> got; Move m;
    while (pk.next(m)) { got.push_back(m); if (got.size() > 300) break; }
    ++checked;
    if (setstr(got) != setstr(ref) || got.size() != ref.size()) { ++fails; std::cout << "FAIL set mismatch: " << p.fen() << " got " << got.size() << " want " << ref.size() << "\n"; return; }
    if (trial == 1 && !got.empty() && !(got[0] == first)) { ++fails; std::cout << "FAIL TT move not first: " << p.fen() << "\n"; return; }
  }
}
static void walk(Position& p, Search& s, std::mt19937& rng, int depth) {
  check_pos(p, s, rng, depth);
  if (depth == 0) return;
  MoveList l; generate_legal(p, l);
  if (!l.n) return;
  for (int k = 0; k < 3; ++k) { Move m = l.m[rng() % l.n]; Undo u; p.make(m, u); walk(p, s, rng, depth - 1); p.unmake(m, u); }
}
int main(int argc, char** argv) {
  std::mt19937 rng(12345);
  auto sp = std::make_unique<Search>(); Search& s = *sp;
  for (const char* f : FENS) { Position p; p.set_fen(f); walk(p, s, rng, 6); }
  std::cout << "picker position/trial checks: " << checked << " fails so far: " << fails << "\n";
  // search legality + nodes measurement
  std::shared_ptr<const nnue::Network> net;
  if (argc > 1) { std::string err; net = nnue::load_file(argv[1], err); if (!net) std::cout << "net load failed: " << err << "\n"; }
  const int depth = 9;
  long long n_off = 0, n_on = 0;
  for (const char* f : FENS) {
    Position p; p.set_fen(f);
    MoveList l; generate_legal(p, l);
    if (!l.n) continue;
    for (int on = 0; on < 2; ++on) {
      auto sep = std::make_unique<Search>(); Search& se = *sep; se.params.staged_picker = on; se.apply_params(); if (net) se.ev_.set_network(net);
      Limits lim; lim.depth = depth;
      SearchResult r = se.run(p, {}, lim);
      if (std::find(l.begin(), l.end(), r.best) == l.end()) { ++fails; std::cout << "FAIL illegal bestmove " << r.best.str() << " on " << f << " on=" << on << "\n"; }
      (on ? n_on : n_off) += (long long)r.nodes;
    }
  }
  std::cout << "nodes to depth " << depth << " over " << (sizeof(FENS) / sizeof(*FENS)) << " FENs: off=" << n_off << " on=" << n_on
            << " ratio=" << double(n_on) / double(std::max<long long>(1, n_off)) << " (ordering/speed metric only, no strength claim)\n";
  std::cout << (fails ? "FAILED\n" : "ALL OK\n");
  return fails ? 1 : 0;
}
