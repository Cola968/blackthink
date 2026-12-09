#include "movegen.hpp"
#include <cstdint>
#include <cstdio>
#include <random>
using namespace bt;
int main() {
  std::mt19937_64 rng(20261208);
  std::uint64_t digest=1469598103934665603ULL, checked=0, moves=0;
  auto mix=[&](std::uint64_t v){digest^=v;digest*=1099511628211ULL;};
  for(int g=0;g<300;++g){
    Position p;
    for(int ply=0;ply<160;++ply){
      for(int sq=0;sq<64;++sq)for(Color c:{WHITE,BLACK}){mix(p.attacked(sq,c));++checked;}
      MoveList l;generate_legal(p,l);mix(l.n);
      for(Move m:l){mix(m.v);++moves;}
      if(!l.n)break;
      Undo u;p.make(l.m[rng()%l.n],u);
      if(p.key()!=p.compute_key())return 2;
    }
  }
  std::printf("attack_queries=%llu legal_moves=%llu digest=%016llx\n",(unsigned long long)checked,(unsigned long long)moves,(unsigned long long)digest);
}
