#pragma once
// MOB1: capped summed pseudo-quiet bishop mobility outside opponent pawn attack mask.
// No A5/KZ/PIN combination. No legal mobility or hypothetical exchange inference.
#include "position.hpp"
#include "attacks.hpp"
#include <array>
#include <algorithm>
namespace bt::research {
constexpr int MOB_ROWS=54, MOB_WIDTH=16, MOB_BUCKETS=8;
using MobIds=std::array<int,2>;
struct MobCounts { unsigned bishop[2]{}; };
inline MobCounts mob_counts(const Position& p) {
  MobCounts r{};
  const U64 occ=p.occupied();
  for(int c=0;c<2;++c) {
    const Color col=Color(c), enemy=Color(c^1);
    const U64 safe=~(occ|att::pawn_all(enemy,p.pieces(enemy,PAWN)));
    unsigned n=0;
    for(U64 bishops=p.pieces(col,BISHOP);bishops;bishops&=bishops-1) {
      n+=__builtin_popcountll(att::bishop(__builtin_ctzll(bishops),occ)&safe);
    }
    r.bishop[c]=std::min(n,26u);
  }
  return r;
}
inline MobIds mob_ids(const MobCounts& c, Color stm) {
  return {int(c.bishop[int(stm)]),27+int(c.bishop[int(stm)^1])};
}
}
