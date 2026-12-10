#include "tt.hpp"
#include <cassert>
#include <iostream>
using namespace bt;
int main() {
  TranspositionTable tt(1);
  assert(tt.entries()==65536);
  TTEntry e;
  constexpr U64 n=1<<14; // 1MiB/64-byte cluster
  for (int i=0;i<4;++i) tt.store(7+i*n,Move(),100+i,10+i,BOUND_EXACT);
  for (int i=0;i<4;++i) {
    assert(tt.probe(7+i*n,e)&&e.score==100+i);
  }
  assert(!tt.probe(7+4*n,e));
  tt.store(7+4*n,Move(),300,20,BOUND_EXACT);
  assert(!tt.probe(7,e));
  assert(tt.probe(7+4*n,e)&&e.score==300);
  for (int i=1;i<4;++i) assert(tt.probe(7+i*n,e));
  tt.store(7+4*n,Move(),1,1,BOUND_UPPER);
  assert(tt.probe(7+4*n,e)&&e.depth==20);
  tt.new_search();
  tt.store(7+4*n,Move(),1,1,BOUND_UPPER);
  assert(tt.probe(7+4*n,e)&&e.depth==1);
  tt.clear();
  assert(tt.hashfull()==0&&!tt.probe(7+4*n,e));
  tt.store(0,Move(),22,9,BOUND_EXACT);
  assert(tt.probe(0,e)&&e.score==22);
  tt.prefetch(0);
  assert(score_from_tt(score_to_tt(31995,3),3)==31995);
  std::cout<<"TT cluster collision, aging, full key and mate tests OK\n";
}
