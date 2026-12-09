#include "see.hpp"
#include "movegen.hpp"
#include <iostream>
#include <random>
using namespace bt;
int main(){std::mt19937 rng(20261208);uint64_t digest=0,n=0,positions=0;
for(int g=0;g<1600;g++){Position p;for(int j=0;j<100;j++){
 MoveList l;generate_legal(p,l);if(!l.n)break;positions++;
 for(Move m:l)if(m.is_capture()||m.is_promo()){
  for(int t:{-300,-100,0,100,300}){digest=digest*131+see_ge(p,m,t);n++;}
 }
 Undo u;p.make(l.m[rng()%l.n],u);
}}
std::cout<<"positions="<<positions<<" checks="<<n<<" digest="<<digest<<"\n";}
