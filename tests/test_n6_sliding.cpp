#include "sliding.hpp"
#include <iostream>
#include <random>
#include <stdexcept>
using namespace bt;
U64 slow(int sq,U64 occ,bool bishop){
  constexpr int df[8]={1,-1,1,-1,1,-1,0,0};
  constexpr int dr[8]={1,1,-1,-1,0,0,1,-1};
  U64 a=0;
  for(int d=bishop?0:4;d<(bishop?4:8);++d){
    for(int f=sq%8+df[d],r=sq/8+dr[d];f>=0&&f<8&&r>=0&&r<8;f+=df[d],r+=dr[d]){
      U64 b=U64(1)<<(r*8+f);a|=b;if(occ&b)break;
    }
  }
  return a;
}
int main(){
#if defined(BT_EXPERIMENTAL_PEXT) && defined(__BMI2__)
  std::mt19937_64 rng(13);std::uint64_t tests=0;
  for(bool bishop:{false,true}){
    auto& t=bishop?sliding::bishop_table():sliding::rook_table();
    for(int sq=0;sq<64;++sq){
      U64 mask=t.masks[sq],sub=0;
      do{
        for(U64 occ:{sub,sub|~mask,sub|(rng()&~mask)}){
          auto a=t.get(sq,occ);
          if(a!=slow(sq,occ,bishop))return 2;
          ++tests;
        }
        sub=(sub-mask)&mask;
      }while(sub);
      for(int i=0;i<10000;++i){U64 occ=rng();if(t.get(sq,occ)!=slow(sq,occ,bishop))return 3;++tests;}
    }
    std::cout<<(bishop?"bishop":"rook")<<" entries "<<t.attacks.size()<<"\n";
  }
  std::cout<<tests<<" exact attacks\n";
#else
  std::cout<<"BMI2 not built; ray fallback\n";
#endif
}
