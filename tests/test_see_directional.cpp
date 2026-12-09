#include "movegen.hpp"
#include "see.hpp"
#include <iostream>
#include <random>
namespace bt { bool see_ge_reference(const Position&,Move,int); int see_value_reference(const Position&,Move); }
using namespace bt;
int main() {
  std::mt19937_64 rng(20261209);
  unsigned long long positions=0,moves=0,thresholds=0,exact=0;
  auto check=[&](Position& p,MoveList& l) {
    generate_legal(p,l);
    ++positions;
    for(Move m:l) {
      ++moves;
      for(int t:{-1000,-300,-100,-1,0,1,100,300,1000}) {
        ++thresholds;
        if(see_ge(p,m,t)!=see_ge_reference(p,m,t)){
          std::cerr<<p.fen()<<" "<<m.str()<<" "<<t<<"\n";return false;
        }
      }
      if(m.is_capture()||m.is_promo()){
        ++exact;
        if(see_value(p,m)!=see_value_reference(p,m)){
          std::cerr<<"exact: "<<p.fen()<<" "<<m.str()<<"\n";return false;
        }
      }
    }
    return true;
  };
  for(int g=0;g<300;++g){
    Position p;
    for(int ply=0;ply<160;++ply){
      MoveList l;if(!check(p,l))return 1;if(!l.n)break;
      Undo u;p.make(l.m[rng()%l.n],u);
    }
  }
  for(const char* f:{"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1","rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    "1r2k3/P7/8/8/8/8/7p/4K3 w - - 0 1"}){
    Position p;if(!p.set_fen(f))return 2;MoveList l;if(!check(p,l))return 1;
  }
  std::cout<<"positions="<<positions<<" moves="<<moves<<" threshold_comparisons="<<thresholds<<" exact_comparisons="<<exact<<" mismatches=0\n";
}
