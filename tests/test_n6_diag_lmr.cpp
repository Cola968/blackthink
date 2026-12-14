#include <iostream>
#include "search.hpp"
using namespace bt;
static SearchResult run(const char* fen, int fractional, int disabled) {
  Position p;
  if (!p.set_fen(fen)) throw std::runtime_error("invalid FEN");
  Search s(16);
  s.params.lmr_frac = fractional;
  s.params.diag_no_lmr = disabled;
  s.apply_params();
  Limits lim; lim.depth = 8;
  return s.run(p, {}, lim);
}
int main() {
  const char* fens[] = {Position::START_FEN, "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"};
  bool changed = false;
  for (const char* fen : fens) {
    const auto a=run(fen,0,1),b=run(fen,1,1),c=run(fen,1,0);
    changed |= c.nodes!=b.nodes;
    std::cout << "NoLMR integer=" << a.nodes << " fractional=" << b.nodes << " fraction enabled=" << c.nodes << "\n";
    if(a.nodes!=b.nodes || a.best!=b.best || a.score!=b.score || a.pv!=b.pv) return 1;
  }
  return changed?0:2;
}
