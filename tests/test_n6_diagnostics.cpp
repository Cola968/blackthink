#include <cstdio>
#include <memory>
#include "search.hpp"
using namespace bt;
int main() {
  Position p;
  Move m = parse_uci_move(p, "e2e4");
  Position child = p;
  Undo u; child.make(m, u);
  Limits lim; lim.depth = 1; lim.searchmoves = {m};
  auto a = std::make_unique<Search>(8);
  auto b = std::make_unique<Search>(8);
  b->params.diag_no_ttcut = 1;
  for (auto* s : {a.get(), b.get()})
    s->tt.store(child.key(), std::uint8_t(child.halfmove), Move(), 15000, 0, BOUND_EXACT);
  auto ra = a->run(p, {}, lim);
  auto rb = b->run(p, {}, lim);
  if (ra.score != -15000 || rb.score == -15000) {
    std::printf("FAIL qsearch TT diagnostic: %d %d\n", ra.score, rb.score);
    return 1;
  }
  a->clear(); b->clear();
  a->params.diag_no_lmr = b->params.diag_no_lmr = 1;
  b->params.diag_no_ttcut = 0;
  b->params.lmr_frac = 1;
  a->apply_params(); b->apply_params();
  lim.depth = 7; lim.searchmoves.clear();
  ra = a->run(p, {}, lim); rb = b->run(p, {}, lim);
  if (ra.best != rb.best || ra.score != rb.score || ra.nodes != rb.nodes || ra.pv != rb.pv) {
    std::printf("FAIL fractional LMR diagnostic: %llu vs %llu\n",
       (unsigned long long)ra.nodes, (unsigned long long)rb.nodes);
    return 1;
  }
  std::puts("ok qsearch TT and fractional LMR diagnostic switches");
  return 0;
}
