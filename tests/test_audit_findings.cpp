// Gate 1 (Operation 3600): reproduces the five findings of docs/audit/search-20261226 against the real search source of 39f631be.
// Each check states the behaviour AS IT IS; "REPRODUCED" means the finding is real. search.cpp is included to reach its statics.
#include <atomic>
#include <chrono>
#include <cstdint>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
#define private public
#include "../src/search.cpp"
#undef private
#include <iostream>
using namespace bt;

static int fails = 0;
static void check(bool ok, const std::string& what) { std::cout << (ok ? "REPRODUCED " : "NOT REPRODUCED ") << what << "\n"; if (!ok) ++fails; }

static std::unique_ptr<Search> make(const char* fen, Position& p) {
  if (!p.set_fen(fen)) { std::cout << "bad FEN " << fen << "\n"; ++fails; }
  auto s = std::make_unique<Search>();
  return s;
}

static void start(Search& s, const Position& p) {
  s.apply_params();
  s.pos_ = p;
  s.ev_.reset(p);
  Limits lim;
  lim.infinite = true;
  s.limits_ = lim;
  s.prepare_clock(false);
  s.start_tp_ = std::chrono::steady_clock::now();
  s.keys_.assign(2, p.key() ^ 0x9E3779B97F4A7C15ULL);
  s.keys_[1] = p.key();
  s.root_index_ = 0;
  s.nodes_ = 0;
}

// 1: history pruning has no check/mate exception
static int mate_score(int hist_prune) {
  Position p;
  auto s = make("6k1/5ppp/r7/8/8/1q6/5PPP/3R2K1 w - - 1 2", p);
  s->params.futility = 0;
  s->params.hist_prune = hist_prune;
  start(*s, p);
  Move ttm;
  MoveList l;
  generate_legal(p, l);
  for (Move m : l)
    if (m.str() == "d1c1") ttm = m;
  s->history_[WHITE][3][59] = -12000;  // the mating move d1d8 has a very bad history
  s->tt.store(p.key(), std::uint8_t(p.halfmove), ttm, -50, 0, BOUND_LOWER);
  return s->negamax(1, 0, 1, 1);
}

// 2 and 3: a stalemate (black to move) that must score 0
static const char* STALEMATE = "R5bk/8/5KB1/8/8/8/8/8 b - - 0 1";
static int stalemate_qsearch(int stale_lazy) {
  Position p;
  auto s = make(STALEMATE, p);
  s->params.qstale_lazy = stale_lazy;
  start(*s, p);
  return s->qsearch(-VALUE_INF, VALUE_INF, 1, -1);
}
static int stalemate_rfp(int lite_legal) {
  Position p;
  auto s = make(STALEMATE, p);
  s->params.lite_legal = lite_legal;
  start(*s, p);
  return s->negamax(1, -20001, -20000, 1);  // any static value beats this beta: reverse futility returns
}

// 5: internal iterative reduction also shortens the root
static int root_stored_depth(int iir) {
  Position p;
  auto s = make("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3", p);
  s->params.iir = iir;
  start(*s, p);
  s->negamax(4, -VALUE_INF, VALUE_INF, 0);
  TTEntry e{};
  return s->tt.probe(p.key(), std::uint8_t(p.halfmove), e) ? e.depth : -1;
}

int main() {
  const int off = mate_score(0), on = mate_score(1);
  check(off == VALUE_MATE - 2 && on != VALUE_MATE - 2,
        "1 HistPrune skips a quiet mating move (HistPrune=0 score " + std::to_string(off) + ", =1 score " + std::to_string(on) + ")");
  {
    Position p;
    p.set_fen(STALEMATE);
    MoveList l;
    generate_legal(p, l);
    check(l.begin() == l.end() && !p.in_check(), "test position is a stalemate");
  }
  const int q0 = stalemate_qsearch(0), q1 = stalemate_qsearch(1);
  check(q0 == 0 && q1 != 0, "2 QStaleLazy scores a stalemate by stand pat (off " + std::to_string(q0) + ", on " + std::to_string(q1) + ")");
  const int r0 = stalemate_rfp(0), r1 = stalemate_rfp(1);
  check(r0 == 0 && r1 != 0, "3 LiteLegal: reverse futility returns the static value in a stalemate (off " + std::to_string(r0) + ", on " + std::to_string(r1) + ")");
  {
    Position with, without;
    with.set_fen("k6B/8/8/8/8/8/8/K7 w - - 0 1");     // white bishop on h8 (square 63)
    without.set_fen("k7/8/8/8/8/8/8/K7 w - - 0 1");
    check(minor_index(with) == minor_index(without), "4 minor_index ignores a white bishop on h8");
  }
  const int d0 = root_stored_depth(0), d1 = root_stored_depth(1);
  check(d0 == 4 && d1 == 3, "5 IIR shortens a root search without a hash move (stored depth " + std::to_string(d0) + " without IIR, " + std::to_string(d1) + " with)");
  std::cout << (fails ? "SOME FINDINGS NOT REPRODUCED\n" : "all five findings reproduced\n");
  return fails ? 1 : 0;
}
