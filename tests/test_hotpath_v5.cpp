#include "movegen.hpp"
#include <iostream>
#include <random>
using namespace bt;
int main(){
 std::mt19937_64 rng(2026121901);U64 digest=1469598103934665603ULL;unsigned long long positions=0,moves=0,tacs=0;
 auto mix=[&](U64 v){digest^=v;digest*=1099511628211ULL;};
 auto check=[&](Position& p,MoveList& all){
   auto key=p.key();auto fen=p.fen();MoveList tac;
   generate_legal(p,all);generate_legal_tactical(p,tac);
   MoveList known,kt; const bool incheck=p.in_check(); generate_legal(p,known,incheck);generate_legal_tactical(p,kt,incheck);
   if(known.n!=all.n||kt.n!=tac.n||has_legal_move(p,incheck)!=(all.n!=0))return false;
   for(int i=0;i<all.n;++i)if(known.m[i]!=all.m[i])return false;
   for(int i=0;i<tac.n;++i)if(kt.m[i]!=tac.m[i])return false;
   if(p.key()!=key||p.fen()!=fen||has_legal_move(p)!=(all.n!=0))return false;
   int n=0;for(Move m:all)if(m.is_capture()||m.is_promo()){if(n>=tac.n||!(tac.m[n]==m))return false;++n;}
   if(n!=tac.n)return false;
   mix(all.n);for(Move m:all)mix(m.v);mix(tac.n);for(Move m:tac)mix(m.v);
   ++positions;moves+=all.n;tacs+=tac.n;return true;
 };
 for(int i=0;i<800;++i){Position p;
   for(int ply=0;ply<160;++ply){MoveList l;if(!check(p,l))return 1;if(!l.n)break;Undo u;p.make(l.m[rng()%l.n],u);if(p.key()!=p.compute_key())return 2;}
 }
 const char* fens[]={"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1","8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1","rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8","4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1","7k/6Q1/6K1/8/8/8/8/8 b - - 100 1","6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 99 1"};
 for(auto f:fens){Position p;if(!p.set_fen(f))return 3;MoveList l;if(!check(p,l))return 4;mix(perft(p,3));}
 std::cout<<"positions="<<positions<<" legal="<<moves<<" tactical="<<tacs<<" digest="<<std::hex<<digest<<"\n";
}
