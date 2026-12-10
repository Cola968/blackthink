// Run explicitly with the immutable N4 EvalFile; no external reference scores.
#include "search.hpp"
#include <iostream>
using namespace bt;
int main(int argc, char** argv) {
  if (argc != 2) { std::cerr << "usage: test_n4_safety <N4 EvalFile>\n"; return 2; }
  std::string err;
  auto net = nnue::load_file(argv[1], err);
  if (!net || net->hidden != 256) { std::cerr << "N4 H256 load: " << err << '\n'; return 2; }
  int failures = 0;
  auto check = [&](bool ok, const char* name) {
    std::cout << (ok ? "PASS " : "FAIL ") << name << '\n'; failures += !ok;
  };
  Position p;
  if (!p.set_fen("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1")) return 2;
  Search s; s.ev_.set_network(net);
  Limits restricted; restricted.depth = 1; restricted.searchmoves = {parse_uci_move(p, "d1a1")};
  TTEntry e;
  auto bad = s.run(p, {}, restricted);
  check(bad.best == restricted.searchmoves.front() && bad.score < VALUE_MATE_BOUND, "restricted non-mating move");
  check(!s.tt.probe(p.key(), e), "restricted root TT isolated");
  Limits full; full.depth = 1;
  auto good = s.run(p, {}, full);
  check(good.best.str() == "d1d8" && good.score == VALUE_MATE - 1, "unrestricted mate in one");
  s.run(p, {}, restricted);
  check(s.tt.probe(p.key(), e) && e.bound == BOUND_EXACT && e.score == VALUE_MATE - 1 && e.tt_move() == good.best,
        "restricted root preserves exact mate entry");
  Position dead;
  if (!dead.set_fen("7k/8/8/8/5B2/2b5/8/K1B5 w - - 0 1")) return 2;
  Search d; d.ev_.set_network(net); Limits l; l.depth = 2;
  check(dead.insufficient_material() && d.run(dead, {}, l).score == 0, "dead same-square-colour bishops score zero");
  Position promo;
  if (!promo.set_fen("7k/P4K2/6B1/8/8/2b5/8/8 w - - 0 1")) return 2;
  Search m; m.ev_.set_network(net); Limits pl; pl.depth = 1; pl.searchmoves = {parse_uci_move(promo, "a7a8q")};
  check(!promo.insufficient_material() && m.run(promo, {}, pl).score == VALUE_MATE - 1, "opposite bishops with pawn retain mate in one");
  // Deliberately seed an old-evaluator exact entry at a forced search child.
  // Switching the teacher must invalidate its score without any caller action.
  Position start, child = start;
  Move forced = parse_uci_move(start, "e2e4");
  Undo undo; child.make(forced, undo);
  Limits one; one.depth = 1; one.searchmoves = {forced};
  Search warm, cold;
  warm.tt.store(child.key(), Move(), 1234, 1, BOUND_EXACT);
  warm.ev_.set_network(net); cold.ev_.set_network(net);
  auto a = warm.run(start, {}, one), b = cold.run(start, {}, one);
  check(a.score == b.score, "network replacement invalidates old TT scores");
  warm.tt.store(child.key(), Move(), 1234, 1, BOUND_EXACT);
  warm.ev_.set_hybrid(true);
  Search hybrid; hybrid.ev_.set_network(net); hybrid.ev_.set_hybrid(true);
  a = warm.run(start, {}, one); b = hybrid.run(start, {}, one);
  check(a.score == b.score, "EvalMode replacement invalidates old TT scores");
  // Actual N4, not the classical evaluator: tactical and endgame release gate.
  struct TacticalCase { const char* fen; const char* best; int mate; int nodes; const char* name; };
  const TacticalCase cases[] = {
    {"6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", "d1d8", 1, 250000, "N4 back rank mate in 1"},
    {"r2qkb1r/pp2nppp/3p4/2pNN1B1/2BnP3/3P4/PPP2PPP/R2bK2R w KQkq - 1 1", "d5f6", 2, 250000, "N4 mate in 2"},
    {"r5rk/5p1p/5R2/4B3/8/8/7P/7K w - - 0 1", "f6a6", 3, 250000, "N4 mate in 3"},
    {"rnb1kbnr/pppp1ppp/8/4p3/4P2q/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3", "f3h4", 0, 250000, "N4 hanging queen"},
    {"7k/8/6K1/8/8/8/8/5Q2 w - - 0 1", "f1f8", 1, 250000, "N4 mate instead of stalemate"},
    {"8/k7/3p4/p2P1p2/P2P1P2/8/8/K7 w - - 0 1", "a1b1", 0, 4000000, "N4 Fine 70 pawn zugzwang"},
    {"8/8/8/2p5/1pp5/brpp4/qpprpK1P/1nkbn3 w - - 0 1", "f2e1", 16, 4000000, "N4 zugzwang mate in 16"}
  };
  for (const auto& tc : cases) {
    Position bp;
    if (!bp.set_fen(tc.fen)) return 2;
    Search search; search.ev_.set_network(net); search.params.lazy_legal = 1;
    Limits limit; limit.nodes = tc.nodes;
    auto result = search.run(bp, {}, limit);
    check(result.best.str() == tc.best &&
          (!tc.mate || result.score == VALUE_MATE - (2 * tc.mate - 1)), tc.name);
  }
  return failures ? 1 : 0;
}
