// LmrCutoffCnt: off must leave the tree of the base build untouched; on must count child-ply cutoffs and reduce more.
#include <chrono>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#define private public
#include "search.hpp"
#undef private
#include "uci.hpp"

using namespace bt;
static void check(bool result, const std::string& message) {
  if (!result) throw std::runtime_error(message);
}

struct Sig { const char* fen; const char* best; std::uint64_t nodes; };
// Recorded from the base build without this option (classical evaluation, Hash 16, depth 9, fresh Search per position).
static const Sig BASE[] = {
    {"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "b1c3", 58520},
    {"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "d5e6", 144491},
    {"r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", "c3d5", 75856},
    {"rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", "d7c8q", 23607},
    {"r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3", "d2d4", 77140},
    {"8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "b4f4", 36732},
};
static constexpr int DEPTH = 9;

static SearchResult search(const char* fen, int option, bool fractional = false) {
  auto s = std::make_unique<Search>(16);
  if (option >= 0) check(set_search_parameter(s->params, "LmrCutoffCnt", option), "option accepted");
  s->params.lmr_frac = fractional;
  s->apply_params();
  Position p;
  check(p.set_fen(fen), "valid FEN");
  Limits lim;
  lim.depth = DEPTH;
  return s->run(p, {}, lim);
}

// One direct negamax call at ply 0 with the child-ply counter preset: nothing on this path clears slot 1.
static std::uint64_t preset_nodes(int option, int preset, bool fractional) {
  auto s = std::make_unique<Search>(16);
  s->params.lmr_cutoff_cnt = option;
  s->params.lmr_frac = fractional;
  s->apply_params();
  check(s->pos_.set_fen(BASE[0].fen), "valid FEN");  // no root captures: the first reduced moves see a low counter
  s->ev_.reset(s->pos_);
  s->keys_ = {s->pos_.key()};
  s->limits_.infinite = true;
  s->prepare_clock(false);
  s->start_tp_ = std::chrono::steady_clock::now();
  s->cutoff_cnt_[1] = preset;
  s->cutoff_cnt_[2] = 1000000;  // must be cleared on entry when the option is on
  s->negamax(5, -VALUE_INF, VALUE_INF, 0);
  check(option ? s->cutoff_cnt_[2] < 1000000 : s->cutoff_cnt_[2] == 1000000, "slot ply + 2 cleared only when on");
  return s->nodes_;
}

int main() {
  try {
    SearchParams params;
    check(params.lmr_cutoff_cnt == 0, "default off");
    check(!set_search_parameter(params, "LmrCutoffCnt", 2), "range is 0..1");

    bool changed = false;
    for (const Sig& b : BASE) {
      for (int option : {-1, 0}) {  // untouched default and explicit 0
        const SearchResult r = search(b.fen, option);
        check(r.nodes == b.nodes && r.best.str() == b.best,
              std::string("off differs from base: ") + b.fen + " got " + r.best.str() + " " + std::to_string(r.nodes));
      }
      const SearchResult on = search(b.fen, 1), again = search(b.fen, 1);
      check(on.nodes == again.nodes && on.best == again.best, "on is deterministic");
      changed |= on.nodes != b.nodes;
    }
    check(changed, "on changes the tree");

    for (bool fractional : {false, true}) {
      check(preset_nodes(0, 0, fractional) == preset_nodes(0, 100, fractional), "off ignores the counter");
      // Child cutoffs raise the counter during the search, so only the two sides of the limit are comparable here.
      check(preset_nodes(1, LMR_CUTOFF_LIMIT + 1, fractional) == preset_nodes(1, 1000, fractional), "one extra ply, not graded");
      check(preset_nodes(1, 0, fractional) != preset_nodes(1, 1000, fractional), "above the limit reduces more");
    }

    for (int option : {0, 1}) {
      auto w = std::make_unique<Search>(16);
      w->params.lmr_cutoff_cnt = option;
      Position q;
      check(q.set_fen(BASE[1].fen), "valid FEN");
      Limits l;
      l.depth = DEPTH;
      w->run(q, {}, l);
      std::uint64_t counted = 0;
      for (int c : w->cutoff_cnt_) counted += std::uint64_t(c);
      check((counted > 0) == (option == 1), "cutoffs are counted only when on");
    }

    // A reused Search must not carry counters from one run into the next.
    auto s = std::make_unique<Search>(16);
    s->params.lmr_cutoff_cnt = 1;
    Position p;
    check(p.set_fen(BASE[1].fen), "valid FEN");
    Limits lim;
    lim.depth = DEPTH;
    const auto first = s->run(p, {}, lim);
    s->clear();
    for (int& c : s->cutoff_cnt_) c = 1000;
    check(s->run(p, {}, lim).nodes == first.nodes, "counters reset per run");

    std::cout << "lmr_cutoff_cnt ok\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "FAILED: " << e.what() << '\n';
    return 1;
  }
}
