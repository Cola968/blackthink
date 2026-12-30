#pragma once
// XRQ1: queen-target exactly-one-blocker latent opposing-slider rays.
// Count queen-side blocker vs slider-side blocker separately; no direct attacks.
#include "position.hpp"
#include "attacks.hpp"
#include <array>
#include <algorithm>
namespace bt::research {
constexpr int XRQ_ROWS=36, XRQ_WIDTH=16, XRQ_BUCKETS=8;
using XrqIds=std::array<int,4>;
struct XrqCounts { unsigned defender[2]{}, attacker[2]{}; };
inline XrqCounts xrq_counts(const Position& p) {
  XrqCounts r{};
  const U64 occ=p.occupied();
  for(int c=0;c<2;++c) {
    const Color col=Color(c), enemy=Color(c^1);
    const U64 d=p.pieces(enemy,BISHOP)|p.pieces(enemy,QUEEN);
    const U64 o=p.pieces(enemy,ROOK)|p.pieces(enemy,QUEEN);
    unsigned defender=0,attacker=0;
    for(U64 queens=p.pieces(col,QUEEN);queens;queens&=queens-1) {
      const int q=__builtin_ctzll(queens);
      for(U64 snipers=(att::bishop(q,0)&d)|(att::rook(q,0)&o);snipers;snipers&=snipers-1) {
        const U64 b=att::T.between[q][__builtin_ctzll(snipers)] & occ;
        if(b && !(b&(b-1))) {
          if(b&p.occupied(col)) ++defender;
          else ++attacker;
        }
      }
    }
    r.defender[c]=std::min(defender,8u);r.attacker[c]=std::min(attacker,8u);
  }
  return r;
}
inline XrqIds xrq_ids(const XrqCounts& c, Color stm) {
  const int s=int(stm), t=s^1;
  return {int(c.defender[s]),9+int(c.attacker[s]),18+int(c.defender[t]),27+int(c.attacker[t])};
}
}
