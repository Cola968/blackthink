#include "pawn_relation.hpp"
#include <iostream>
#include <cassert>
#include <string>
using namespace bt::research_pawn_relation;
int main() {
  Weights w{};
  for(int i=0;i<FEATURES;++i) {int q;if(!(std::cin>>q)||q<-MAX_WEIGHT||q>MAX_WEIGHT)return 3;w[i]=q;}
  Head off(w), neutral(Weights{},true), on(w,true);
  Cache cache;
  Board a,b;int stm;
  while (std::cin>>a>>b>>stm) {
    try {
      const auto x=cache.get(a,b);
      const auto direct=signed_white(a,b);
      assert(x==direct);
      assert(off.eval(a,b,stm!=0)==0 && off.cache().hit==0 && off.cache().miss==0);
      assert(neutral.eval(a,b,stm!=0)==0);
      const int y=on.eval(a,b,stm!=0);
      assert(y==eval_cp(direct,w,stm!=0));
      for(auto z:x) std::cout<<z<<' ';
      std::cout<<y<<' '<<cache.hit<<' '<<cache.miss<<' '<<cache.replacement<<'\n';
    } catch (const std::invalid_argument&) {
      std::cout<<"REJECT\n";
    }
  }
  try {
    auto bad=w;bad[0]=MAX_WEIGHT+1;Head fail(bad);return 4;
  } catch(const std::invalid_argument&) {}
}
