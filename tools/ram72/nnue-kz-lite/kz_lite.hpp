#pragma once
// RESEARCH_ONLY prototype. No consumer integrated, no engine build/runtime claims.
// Include from src/nnue, adjust include directories to src. Existing integer accumulator untouched.
#include "position.hpp"
#include "attacks.hpp"
#include <array>
namespace bt::research {
constexpr int KZ_ROWS=36, KZ_WIDTH=16, KZ_BUCKETS=8;
using KzIds=std::array<int,4>;
inline U64 knight_union(U64 n) {
  U64 a=0;
  while(n){ const int s=__builtin_ctzll(n); n &= n-1; a |= att::T.knight[s]; }
  return a;
}
// Physical color state, completely independent of side to move. Counts distinct empty
// ring squares (adjacent to king, excludes king himself), pseudo-legal attackers:
// pinned knights/pawns intentionally still count; not legal mobility.
struct KzCounts { unsigned pawn[2]{}, knight[2]{}; };
inline KzCounts kz_counts(const Position& pos) {
  KzCounts r{};
  const U64 empty=~pos.occupied();
  for(int c=0;c<2;++c) {
    const Color defender=Color(c), enemy=Color(c^1);
    const U64 ring=att::T.king[pos.king_sq(defender)] & empty;
    r.pawn[c]=__builtin_popcountll(ring & att::pawn_all(enemy,pos.pieces(enemy,PAWN)));
    r.knight[c]=__builtin_popcountll(ring & knight_union(pos.pieces(enemy,KNIGHT)));
  }
  return r;
}
// Same convention as existing deep forward: STM then NSTM. Four role-disjoint rows.
// Horizontal and vertical-color symmetry preserve counts and row ids.
inline KzIds kz_ids(const KzCounts& c, Color stm) {
  const int s=int(stm), t=s^1;
  return {int(c.pawn[s]),9+int(c.knight[s]),18+int(c.pawn[t]),27+int(c.knight[t])};
}
// Optional scalar reference, called after float L1 preactivation z and before clamp / square.
// Weights [bucket][feature][16]; validated finite at load.
inline void kz_add_scalar(float* z,const float* w,int bucket,const KzIds& ids) {
  for(int id:ids) {
    const float* row=w+(bucket*KZ_ROWS+id)*KZ_WIDTH;
    for(int j=0;j<KZ_WIDTH;++j) z[j]+=row[j];
  }
}
} // namespace bt::research
