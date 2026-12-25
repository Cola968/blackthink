#include "search.hpp"
#include <cassert>
#include <iostream>
using namespace bt;
// Test the policy used at the actual negamax TT store site, on the real TT implementation.
int main() {
  const Move none, first(12,28,DOUBLE_PUSH), second(11,27,DOUBLE_PUSH);
  unsigned cases=0;
  for (int enabled : {0,1}) for(int ply : {0,1,6})
  for(bool pv : {false,true}) for(bool excluded : {false,true})
  for(bool exclusion_line : {false,true}) for(Move old : {none,first})
  for(Bound b : {BOUND_UPPER,BOUND_LOWER,BOUND_EXACT})
  for(int score : {-VALUE_MATE_BOUND,-100,0,100,VALUE_MATE_BOUND})
  for(Move stored : {none,first}) for(Move a : {none,second}) {
    bool allowed=enabled && ply>0 && !pv && !excluded && !exclusion_line && old==none;
    auto eligible=detail::tt_upper_hint_eligible(enabled,ply,pv,excluded,exclusion_line,old);
    assert(eligible==allowed);
    auto got=detail::tt_upper_ordering_move(eligible,b,score,stored,a);
    bool expect=allowed && b==BOUND_UPPER && score>-VALUE_MATE_BOUND && score<VALUE_MATE_BOUND && stored==none && !(a==none);
    assert(got==(expect?a:stored)); ++cases;
  }
  for(bool eligible : {false,true}) for(int i : {0,1,3,7}) for(int r : {0,1,2}) {
    assert(detail::tt_upper_searched_hint(eligible,i,r,second)==(eligible&&(i==0||r==0)?second:none)); ++cases;
  }
  assert(SearchParams{}.tt_upper_hint==0);
  // The actual stored score, bound, depth, and clock are identical. Only move changes.
  const U64 key=0x9a8b7c6d5e4f3211ULL; TTEntry ea,eb;
  for(int clock : {0,63,64,99}) {
    TranspositionTable original(1), candidate(1); original.new_search(); candidate.new_search();
    original.store(key,clock,none,-100,5,BOUND_UPPER);
    candidate.store(key,clock,detail::tt_upper_ordering_move(true,BOUND_UPPER,-100,none,second),-100,5,BOUND_UPPER);
    assert(original.probe(key,clock,ea) && candidate.probe(key,clock,eb));
    assert(ea.move==0 && eb.move==second.v);
    assert(ea.key==eb.key && ea.score==eb.score && ea.depth==eb.depth && ea.bound==eb.bound && ea.generation==eb.generation && ea.halfmove==eb.halfmove);
    ++cases;
  }
  std::cout << cases << " cases passed\n";
}
