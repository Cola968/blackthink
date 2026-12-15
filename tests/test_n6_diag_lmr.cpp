#include <iostream>
#include <stdexcept>
#include "search.hpp"
using namespace bt;

static SearchResult run(const char* fen, int fractional, int disabled) {
  Position p;
  if (!p.set_fen(fen)) throw std::runtime_error("invalid FEN");
  Search s(16);
  s.params.lmr_frac = fractional;
  s.params.diag_no_lmr = disabled;
  s.apply_params();
  Limits lim;
  lim.depth = 8;
  return s.run(p, {}, lim);
}

int main() {
  const char* fens[] = {
      Position::START_FEN,
      "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
  };
  bool control_differs = false;
  for (const char* fen : fens) {
    const auto integer_disabled = run(fen, 0, 1);
    const auto fractional_disabled = run(fen, 1, 1);
    const auto fractional_enabled = run(fen, 1, 0);
    control_differs |= fractional_enabled.nodes != fractional_disabled.nodes;
    std::cout << "NoLMR integer=" << integer_disabled.nodes
              << " fractional=" << fractional_disabled.nodes
              << " LMR enabled=" << fractional_enabled.nodes << "\n";
    if (integer_disabled.nodes != fractional_disabled.nodes ||
        integer_disabled.best != fractional_disabled.best ||
        integer_disabled.score != fractional_disabled.score ||
        integer_disabled.pv != fractional_disabled.pv)
      return 1;
  }
  return control_differs ? 0 : 2;
}
