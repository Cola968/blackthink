#include "movegen.hpp"
#include <cstdio>
#include <random>
using namespace bt;
int main() {
  std::mt19937_64 rng(20261209);
  unsigned long long positions=0, checks=0, moves=0;
  auto same=[](const MoveList& a,const MoveList& b) {
    if(a.n != b.n) return false;
    for(int i=0;i<a.n;++i) if(!(a.m[i]==b.m[i]))return false;
    return true;
  };
  for(int g=0;g<1000;++g) {
    Position p;
    for(int ply=0;ply<160;++ply) {
      auto fen=p.fen();auto key=p.key();int c=p.in_check();
      MoveList a,b,t,u;
      generate_legal(p,a);generate_legal(p,b,c);
      generate_legal_tactical(p,t);generate_legal_tactical(p,u,c);
      if(!same(a,b)||!same(t,u)||has_legal_move(p)!=has_legal_move(p,c)||p.key()!=key||p.fen()!=fen)return 1;
      ++positions;checks+=c;moves+=a.n;
      if(!a.n)break;
      Undo undo;p.make(a.m[rng()%a.n],undo);
    }
  }
  std::printf("positions=%llu in_check=%llu exact_legal_moves=%llu\n",positions,checks,moves);
}
