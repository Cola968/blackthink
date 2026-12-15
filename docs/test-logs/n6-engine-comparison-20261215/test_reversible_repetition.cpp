#include "position.hpp"
#include "movegen.hpp"
#include <iostream>
#include <random>
using namespace bt;
int main(){
 std::mt19937 rng(20261215); unsigned tested=0, rejects=0;
 for(int game=0;game<120;++game){ Position p; for(int ply=0;ply<160;++ply){
  MoveList l; generate_legal(p,l); if(!l.n)break;
  for(Move m:l){ Position c=p; Undo u; c.make(m,u); const bool eligible=p.ep==NO_SQ && !m.is_capture() && !m.is_promo() && type_of(p.piece_on(m.from()))!=PAWN && c.castling==p.castling; Move got=p.reversible_move_to_key(c.key());
   if(eligible){++tested;if(got!=m){std::cerr<<p.fen()<<" expected "<<m.str()<<" got "<<got.str()<<'\n';return 1;}}
   else{++rejects;if(got!=Move()){std::cerr<<"false match "<<p.fen()<<" "<<m.str()<<'\n';return 2;}}
  }
  Undo u; p.make(l.m[rng()%l.n],u);
 }}
 std::cout<<"legal reversible comparisons="<<tested<<" ineligible comparisons="<<rejects<<'\n';return !tested;
}
