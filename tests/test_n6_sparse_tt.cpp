#include "tt.hpp"
#include <iostream>
#include <random>
#include <stdexcept>
int main(){
  bt::TranspositionTable normal(1), sparse(1); sparse.enable_sparse_clear();
  std::mt19937_64 rng(13);
  for(int round=0;round<12;++round){
    normal.new_search();sparse.new_search();
    std::vector<bt::U64> keys;
    for(int i=0;i<20000;++i){
      auto k=rng();if(i%5==0)k=0;if(i%7==0)k=123;
      auto h=std::uint8_t(i%110);
      bt::Move m(i%64,(i+17)%64,bt::QUIET);
      auto b=bt::Bound(1+i%3);int sc=i%800-400,depth=i%35;
      normal.store(k,h,m,sc,depth,b);sparse.store(k,h,m,sc,depth,b);keys.push_back(k);
      bt::TTEntry a,c;bool x=normal.probe(k,h,a),y=sparse.probe(k,h,c);
      if(x!=y||(x&&(a.move!=c.move||a.score!=c.score||a.depth!=c.depth||a.bound!=c.bound||a.generation!=c.generation)))return 2;
    }
    if(normal.hashfull()!=sparse.hashfull())return 3;
    normal.clear();sparse.clear();
    for(auto k:keys)for(auto h:{0,64,100}){bt::TTEntry a;if(sparse.probe(k,h,a))return 4;}
  }
  bool refused=false;
  try {auto q=sparse.share();(void)q;}catch(const std::logic_error&){refused=true;}
  if(!refused)return 5;
  auto shared=normal.share();
  try{normal.enable_sparse_clear();return 6;}catch(const std::logic_error&){}
  sparse.resize(2);sparse.store(54,0,{},1,1,bt::BOUND_EXACT);sparse.clear();
  bt::TTEntry a;if(sparse.probe(54,0,a))return 7;
  std::cout<<"240000 store/probe comparisons; clear, collision, sharing refusal, resize PASS\n";
}
