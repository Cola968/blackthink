#include "movegen.hpp"
#include <cstdio>
#include <random>
using namespace bt;
bool equal(const Position& a,const Position& b){
 if(a.fen()!=b.fen()||a.key()!=b.key()||a.occupied()!=b.occupied())return false;
 for(Color c:{WHITE,BLACK})for(int t=0;t<6;t++)if(a.pieces(c,PieceType(t))!=b.pieces(c,PieceType(t)))return false;
 for(int sq=0;sq<64;sq++)if(a.piece_on(sq)!=b.piece_on(sq))return false;
 return true;
}
int main(){
 std::mt19937_64 rng(2026121702); unsigned long long positions=0, moves=0; unsigned long long counts[16]{};
 for(int g=0;g<300;g++){
  Position p;
  for(int ply=0;ply<100;ply++){
   MoveList l;generate_legal(p,l);
   Position before=p;
   for(Move m:l){
    Undo u;p.make(m,u);
    if(p.key()!=p.compute_key())return 1;
    p.unmake(m,u);
    if(!equal(p,before))return 2;
    ++moves;++counts[m.flags()];
   }
   ++positions;
   if(!l.n)break;Undo u;p.make(l.m[rng()%l.n],u);
  }
 }
 std::printf("positions=%llu make_unmake=%llu flags:",positions,moves);
 for(int i=0;i<16;++i)std::printf(" %d:%llu",i,counts[i]);
 std::puts("");
}
