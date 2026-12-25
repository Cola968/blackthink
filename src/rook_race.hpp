#pragma once
#include <bit>
#include "position.hpp"

namespace bt::detail {
// RESEARCH_ONLY: race between an unobstructed sixth-rank passed pawn and
// an opposite seventh-rank pawn obstructed by its own rook. Only R+P vs R+P
// with <=4 pawns (8 pieces total), no EP/castling. No evaluator or move ban.
// One bounded horizon verification ply is used, not a scored endgame oracle.
inline bool rook_race_horizon(const Position& p) {
  if (std::popcount(p.occupied()) > 8 || p.castling || p.ep != NO_SQ || p.halfmove >= 98) return false;
  const U64 wr=p.pieces(WHITE,ROOK), br=p.pieces(BLACK,ROOK);
  if (std::popcount(wr)!=1 || std::popcount(br)!=1) return false;
  const U64 wp=p.pieces(WHITE,PAWN), bp=p.pieces(BLACK,PAWN);
  if (!wp || !bp || (p.occupied() & ~(wr|br|wp|bp|p.pieces(WHITE,KING)|p.pieces(BLACK,KING)))) return false;
  auto eligible=[&](Color c) -> bool {
    const Color other=~c;
    const int delta=c==WHITE?8:-8, od=-delta;
    const int sixth=c==WHITE?5:2, seventh=other==WHITE?6:1;
    U64 our=p.pieces(c,PAWN) & (U64(255)<<(8*sixth));
    U64 opposing=p.pieces(other,PAWN) & (U64(255)<<(8*seventh));
    bool blocked=false;
    while(opposing) {
      const int s=std::countr_zero(opposing);opposing&=opposing-1;
      if(p.piece_on(s+od)==make_piece(other,ROOK)){blocked=true;break;}
    }
    if(!blocked)return false;
    while(our) {
      const int s=std::countr_zero(our);our&=our-1;
      if(p.piece_on(s+delta)!=NO_PIECE || p.piece_on(s+2*delta)!=NO_PIECE)continue;
      bool passed=true;U64 ep=p.pieces(other,PAWN);
      while(ep){const int q=std::countr_zero(ep);ep&=ep-1;
        if(std::abs(s%8-q%8)<=1 && (c==WHITE?q/8>s/8:q/8<s/8)){passed=false;break;}}
      if(passed)return true;
    }
    return false;
  };
  return eligible(WHITE)||eligible(BLACK);
}
}
