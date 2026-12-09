#include "movegen.hpp"
#include <iostream>
#include <random>
#include <unordered_set>
using namespace bt;
int main(){
 std::mt19937 rng(2026121701);
 std::unordered_set<U64> seen;int count=0;
 while(count<1600){
  Position p;
  int plies=4+2*(rng()%3);
  for(int j=0;j<plies;j++){
   MoveList all,quiet;generate_legal(p,all);
   for(auto m:all)if(!m.is_capture()&&!m.is_promo())quiet.add(m);
   if(!quiet.n)break;
   // Own seed, no existing game book or external labels.
   Undo u;p.make(quiet.m[rng()%quiet.n],u);
  }
  if(p.in_check()||!seen.insert(p.key()).second)continue;
  std::cout<<p.fen()<<'\n';++count;
 }
}
