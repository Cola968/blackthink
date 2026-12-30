#pragma once
// PNL1: absolute pins only, from existing exact Position::absolute_pins.
#include "position.hpp"
#include <array>
namespace bt::research {
constexpr int PIN_ROWS=54, PIN_WIDTH=16, PIN_BUCKETS=8;
using PinIds=std::array<int,6>;
struct PinCounts { unsigned pawn[2]{}, minor[2]{}, major[2]{}; };
inline PinCounts pin_counts(const Position& p) {
  PinCounts r{};
  for(int c=0;c<2;++c) {
    const Color col=Color(c);
    const U64 pins=p.absolute_pins(col);
    r.pawn[c]=__builtin_popcountll(pins & p.pieces(col,PAWN));
    r.minor[c]=__builtin_popcountll(pins & (p.pieces(col,KNIGHT)|p.pieces(col,BISHOP)));
    r.major[c]=__builtin_popcountll(pins & (p.pieces(col,ROOK)|p.pieces(col,QUEEN)));
  }
  return r;
}
inline PinIds pin_ids(const PinCounts& c, Color stm) {
  int s=int(stm), t=s^1;
  return {int(c.pawn[s]),9+int(c.minor[s]),18+int(c.major[s]),27+int(c.pawn[t]),36+int(c.minor[t]),45+int(c.major[t])};
}
}
