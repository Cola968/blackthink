// N6 correctness regressions (independent verification 2026-12-14 + own audit): SEE with pinned recapturers and promotion inside the
// sequence, mating captures in qsearch, rule-50 boundary pruning, dead positions with same-coloured bishops. Classical evaluation (no net).
// usage: test_n6_correctness <fixtures-file>   (fixture file: FEN line, UCI move line, repeated)
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <string>
#include <thread>
#include <vector>
#define private public
#include "search.hpp"
#undef private
#include "see.hpp"
#include <fstream>
#include <iostream>
using namespace bt;
static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { ++fails; std::cout << "FAIL: " << msg << "\n"; } else std::cout << "ok:   " << msg << "\n"; } while (0)

static int qs_full(const std::string& fen) {
  Position p; p.set_fen(fen);
  Search s(16); s.apply_params(); s.pos_ = p; s.ev_.reset(p); s.keys_ = {p.key()}; s.root_index_ = 0; s.limits_.infinite = true; s.prepare_clock(false);
  return s.qsearch(-VALUE_INF, VALUE_INF, 0);
}
static int neg(const std::string& fen, int depth, int a, int b, int ply) {
  Position p; p.set_fen(fen);
  Search s(16); s.apply_params(); s.pos_ = p; s.ev_.reset(p); s.keys_ = {p.key()}; s.root_index_ = 0; s.limits_.infinite = true; s.prepare_clock(false);
  return s.negamax(depth, a, b, ply);
}

int main(int argc, char** argv) {
  // 1. SEE: pinned knight cannot recapture on h7 (diagonal pin a1-h8), so Qxh7# is not a losing capture
  { Position p; p.set_fen("7k/R6p/1K3n2/8/7Q/6r1/8/B7 w - - 0 1"); Move m = parse_uci_move(p, "h4h7");
    CHECK(see_ge(p, m, 0), "SEE: Qxh7 not losing when the f6 knight is pinned"); }
  // 2. SEE: promotion by recapture inside the sequence (axb1=Q+ costs the rook exchange far more than a pawn)
  { Position p; p.set_fen("4k3/8/8/8/8/8/pR6/1r2K3 w - - 0 1"); Move m = parse_uci_move(p, "b2b1");
    CHECK(!see_ge(p, m, 0), "SEE: Rxb1 axb1=Q+ is losing"); }
  // Check both sides of the SEE threshold, including a promotion on the third ply.
  auto exchange = [](const char* fen, const char* uci, int expected) {
    Position p;
    const bool valid = p.set_fen(fen);
    Move m = parse_uci_move(p, uci);
    CHECK(valid && m != Move() && see_value(p, m) == expected &&
          see_ge(p, m, expected) && !see_ge(p, m, expected + 1) &&
          see_ge(p, m, 0) == (expected >= 0), std::string("SEE promotion: ") + uci + " " + std::to_string(expected));
  };
  // Qxa8 Nxa8 bxa8=Q gains 710, so Black prefers to stop at +500 for White.
  exchange("r7/1Pn5/7k/8/8/8/8/Q6K w - - 0 1", "a1a8", 500);
  exchange("q6k/8/8/8/8/7K/1pN5/R7 b - - 0 1", "a8a1", 500);
  exchange("7k/8/8/8/8/8/1p5K/r6R w - - 0 1", "h1a1", -850);
  exchange("R6r/1P5k/8/8/8/8/8/7K b - - 0 1", "h8a8", -850);
  // Without a promoting pawn the same queen capture loses 450.
  exchange("r7/2n5/7k/8/8/8/8/Q6K w - - 0 1", "a1a8", -450);
  // A second rook keeps the pawn pinned throughout.
  exchange("rr6/1Pn5/7k/8/8/8/8/QK6 w - - 0 1", "a1a8", -450);
  // Qxb8 removes a bishop. ...Rxb8 releases the c7 pawn for cxb8=Q.
  // Check that the real qsearch retains the winning capture, not just the SEE utility.
  { const char* fen = "1br5/2P5/7k/8/8/8/8/1QK5 w - - 0 1";
    exchange(fen, "b1b8", 330);
    Position p; p.set_fen(fen);
    Search s(16); s.apply_params(); s.pos_ = p; s.ev_.reset(p); s.keys_ = {p.key()};
    s.root_index_ = 0; s.limits_.infinite = true; s.prepare_clock(false);
    const int stand = s.ev_.evaluate(p);
    const int score = s.qsearch(-VALUE_INF, VALUE_INF, 0);
    TTEntry e;
    CHECK(score > stand && s.tt.probe(p.key(), 0, e) && e.tt_move() == parse_uci_move(p, "b1b8"),
          "qsearch retains Qxb8 when Rxb8 releases the promoting pawn"); }
  // 3. SEE sanity (unchanged classic): PxP defended by a pawn; knight takes defended pawn loses
  { Position p; p.set_fen("4k3/8/2p5/3p4/8/4N3/8/4K3 w - - 0 1"); Move m = parse_uci_move(p, "e3d5");
    CHECK(!see_ge(p, m, 0) && see_ge(p, m, -250), "SEE: Nxd5 cxd5 loses material (classic case unchanged)"); }
  // 3b. a pinned piece may still capture along its pin line
  { Position p; p.set_fen("4k3/4r3/8/8/8/8/4R3/4K3 w - - 0 1"); Move m = parse_uci_move(p, "e2e7");
    CHECK(see_ge(p, m, 0), "SEE: Rxe7 along the file is fine"); }
  // 4. qsearch finds the mating captures from the independent fixture list
  if (argc > 1) { std::ifstream f(argv[1]); std::string fen, mv; int n = 0, found = 0;
    while (std::getline(f, fen) && std::getline(f, mv)) { ++n; const int s = qs_full(fen); const bool ok = s >= VALUE_MATE_BOUND; found += ok;
      CHECK(ok, "qsearch finds mate: " + fen + " (" + mv + ") score " + format_score(s)); }
    CHECK(n > 0 && found == n, "all " + std::to_string(n) + " mating fixtures recognised"); }
  // 5. rule-50 boundary: KR v K with halfmove 99 is a draw after any move; pruning must not claim a win
  for (const char* h : {"99", "98"}) { const std::string fen = std::string("7k/8/8/8/8/8/R7/K7 w - - ") + h + " 50";
    for (int d : {2, 7}) { const int s = neg(fen, d, 99, 100, 1); CHECK(s <= 0, "rule-50: " + fen + " depth " + std::to_string(d) + " null-window score " + std::to_string(s) + " <= 0"); } }
  // 5b. root with halfmove >= 100 (draw claimable but not enforced): the engine must still search and find the mate in one
  for (const char* h : {"100", "120"}) { Position p; p.set_fen(std::string("7k/8/6K1/8/8/8/8/R7 w - - ") + h + " 80");
    Search s(16); s.apply_params(); Limits lim; lim.depth = 4; SearchResult r = s.run(p, {}, lim, nullptr);
    CHECK(r.depth > 0 && r.best.str() == "a1a8", std::string("root halfmove ") + h + ": searches and plays Ra8# (got " + r.best.str() + ", depth " + std::to_string(r.depth) + ")"); }
  // 6. dead positions
  auto dead = [](const char* f) { Position p; p.set_fen(f); return p.insufficient_material(); };
  CHECK(dead("b7/k2B4/8/8/2K5/8/8/8 w - - 0 1"), "dead: K+B vs K+B, bishops on the same colour");
  CHECK(!dead("b7/k3B3/8/8/2K5/8/8/8 w - - 0 1"), "not dead: opposite-coloured bishops");
  CHECK(!dead("8/8/8/8/2k5/8/2NN4/K7 w - - 0 1"), "not dead: KNN v K (mate possible by rule)");
  CHECK(dead("8/8/8/8/2k5/8/2B5/K1B5 w - - 0 1") == false, "not dead: opposite-coloured bishops on one side");
  CHECK(dead("8/8/8/8/2k5/8/3B4/K1B5 w - - 0 1"), "dead: two bishops of one colour only");
  CHECK(!dead("8/8/8/8/2k5/8/P7/K1B5 w - - 0 1"), "not dead: pawn on board");
  CHECK(dead("8/8/8/8/2k5/8/8/K1B5 w - - 0 1"), "dead: K+B vs K");
  std::cout << (fails ? "FAILED " : "PASSED ") << fails << " failure(s)\n";
  return fails ? 1 : 0;
}
