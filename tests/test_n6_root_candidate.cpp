#include <cstdio>
#include <memory>
#include "search.hpp"
using namespace bt;

static int failures;
static void check(bool ok, const char* text) {
  std::printf("%s %s\n", ok ? "ok" : "FAIL", text);
  failures += !ok;
}

int main() {
  Position p;
  auto s = std::make_unique<Search>(8);
  s->params.root_candidate_history = 1;
  Limits lim;
  lim.depth = 6;
  auto a = s->run(p, {}, lim);
  s->clear();
  auto b = s->run(p, {}, lim);
  check(a.best == b.best && a.score == b.score && a.nodes == b.nodes && a.pv == b.pv,
        "candidate is deterministic, including after resetting the root");
  Position q = p;
  bool legal = !a.pv.empty() && a.pv[0] == a.best;
  for (auto m : a.pv) {
    if (parse_uci_move(q, m.str()) != m) { legal = false; break; }
    Undo u; q.make(m, u);
  }
  check(legal, "candidate produces a legal PV");
  check(p.set_fen("7k/P7/8/8/8/8/8/7K w - - 0 1"), "promotion fixture");
  lim.depth = 4;
  lim.searchmoves = {parse_uci_move(p, "a7a8n"), parse_uci_move(p, "a7a8r")};
  s->clear();
  auto c = s->run(p, {}, lim);
  check(c.best == lim.searchmoves[0] || c.best == lim.searchmoves[1],
        "restricted root keeps distinct promotion identities");
  lim.searchmoves = {parse_uci_move(p, "a7a8n")};
  auto d = s->run(p, {}, lim);
  check(d.best == lim.searchmoves[0], "new root restriction cannot be overridden by old hints");
  p.set_fen(Position::START_FEN);
  lim.searchmoves.clear();
  lim.nodes = 1;
  lim.depth = 10;
  s->clear();
  auto e = s->run(p, {}, lim);
  check(e.depth == 1 && e.best != Move() && !e.pv.empty(), "node stop retains completed iteration");
  return failures ? 1 : 0;
}
