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
  for (int enabled : {0, 1}) {
    std::cout << "TTEval=" << enabled << "\n";
    Position p;
    if (!p.set_fen("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1")) return 2;
    Search s; s.params.tt_eval = enabled; s.ev_.set_network(net);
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
    Search d; d.params.tt_eval = enabled; d.ev_.set_network(net); Limits l; l.depth = 2;
    check(dead.insufficient_material() && d.run(dead, {}, l).score == 0, "dead same-square-colour bishops score zero");
    Position promo;
    if (!promo.set_fen("7k/P4K2/6B1/8/8/2b5/8/8 w - - 0 1")) return 2;
    Search m; m.params.tt_eval = enabled; m.ev_.set_network(net); Limits pl; pl.depth = 1; pl.searchmoves = {parse_uci_move(promo, "a7a8q")};
    check(!promo.insufficient_material() && m.run(promo, {}, pl).score == VALUE_MATE - 1, "opposite bishops with pawn retain mate in one");
  }
  return failures ? 1 : 0;
}
