#include "sliding.hpp"
#include <random>
#include <iostream>
using namespace bt;
U64 slow(int sq,U64 occ,bool bishop){
  constexpr int df[8]={1,-1,1,-1,1,-1,0,0};
  constexpr int dr[8]={1,1,-1,-1,0,0,1,-1};
  U64 a=0;
  for(int d=bishop?0:4;d<(bishop?4:8);++d)
    for(int f=sq%8+df[d],r=sq/8+dr[d];f>=0&&f<8&&r>=0&&r<8;f+=df[d],r+=dr[d]){
      U64 b=U64(1)<<(r*8+f);a|=b;if(occ&b)break;
    }
  return a;
}
int main(){
  static_assert(sliding::enabled);
  std::mt19937_64 rng(13);unsigned long long tests=0;
  for(int sq=0;sq<64;++sq)for(bool bishop:{false,true}){
    U64 mask=slow(sq,0,bishop),sub=0;
    do{auto occ=sub;if((bishop?sliding::bishop(sq,occ):sliding::rook(sq,occ))!=slow(sq,occ,bishop))return 2;++tests;sub=(sub-mask)&mask;}while(sub);
    for(int i=0;i<10000;++i){U64 occ=rng();if((bishop?sliding::bishop(sq,occ):sliding::rook(sq,occ))!=slow(sq,occ,bishop))return 3;++tests;}
  }
  std::cout<<tests<<" exact attacks\n";
}
