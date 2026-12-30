#pragma once
#include <algorithm>
#include <vector>
#include "movegen.hpp"
namespace bt::claim {
struct Status { bool automatic=false, available=false, mate=false; };
// keys includes current position. Only reversible legal-history suffix is eligible.
// Position's existing G3 key uses legal EP availability and exact castling rights.
inline int occurrences(const Position& p,const std::vector<U64>& keys) {
  int n=1, lim=std::min(p.halfmove,int(keys.size())-1);
  for(int i=2;i<=lim;i+=2) if(keys[keys.size()-1-i]==p.key()) ++n;
  return n;
}
inline Status status(const Position& p,const std::vector<U64>& keys,Move excluded=Move()) {
  const int reps=occurrences(p,keys);
  const bool automatic=p.halfmove>=150 || reps>=5;
  const bool current=p.halfmove>=100 || reps>=3;
  const int lim=std::min(p.halfmove,int(keys.size())-1);
  bool prospective=p.halfmove>=99;
  // A claim by intended legal move requires two previous occurrences of its child key.
  if(!prospective) for(int i=1;i<=lim && !prospective;i+=2)
    for(int j=i+2;j<=lim;j+=2) if(keys[keys.size()-1-i]==keys[keys.size()-1-j]) {prospective=true;break;}
  if(!automatic && !current && !prospective) return {};
  Position legalpos=p; MoveList legal;generate_legal(legalpos,legal);
  if(!legal.n) return {!p.in_check(),false,p.in_check()};
  if(automatic) return {true,false,false};
  if(current) return {false,true,false};
  for(Move m:legal) {
    if(m==excluded) continue;
    Position child=p;Undo u;child.make(m,u);
    if(child.halfmove>=100) return {false,true,false};
    // Capture/pawn move resets clock, so cannot repeat an earlier position.
    if(!child.halfmove) continue;
    int count=1, childlim=std::min(child.halfmove-1,int(keys.size())-1);
    for(int i=1;i<=childlim;i+=2) if(keys[keys.size()-1-i]==child.key() && ++count>=3)
      return {false,true,false};
  }
  return {};
}
inline U64 avalanche(U64 x) {
  x^=x>>30;x*=0xbf58476d1ce4e5b9ULL;x^=x>>27;x*=0x94d049bb133111ebULL;return x^(x>>31);
}
// Claim policy depends on the ordered reversible sequence, not merely board/clock.
// Include exact halfmove, history length and root/null domains; an ordinary 64-bit
// TT collision remains probabilistic as before. No cross-policy reuse intended.
inline U64 tt_key(const Position& p,const std::vector<U64>& keys,bool root,int null_depth) {
  const int lim=std::min(p.halfmove,int(keys.size())-1);
  U64 h=avalanche(0x5d1b834aff7316ddULL ^ U64(p.halfmove) ^ (U64(root)<<32) ^ (U64(null_depth)<<40) ^ (U64(lim)<<48));
  for(int i=lim;i>=0;--i) h=avalanche(h ^ keys[keys.size()-1-i] ^ 0x9e3779b97f4a7c15ULL);
  return avalanche(h ^ p.key());
}
}
