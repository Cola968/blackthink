#include "search.hpp"
#include <cassert>
#include <iostream>
using namespace bt;
// Emulate the exact baseline store arguments for a fail-low node without a prior TT move.
// This is an actual TT storage/probe witness, not a played/real search node.
int main() {
  const U64 key=0xac80ee12389abcdeULL;
  const Move searched(12,28,DOUBLE_PUSH), best_move;
  TranspositionTable table(1);
  TTEntry e;
  assert(!table.probe(key,0,e));
  table.store(key,0,best_move,-100,4,BOUND_UPPER);
  assert(table.probe(key,0,e));
  assert(e.move==0 && e.score==-100 && e.bound==BOUND_UPPER && e.depth==4);
  std::cout << "actual TT upper bound score " << e.score << ", move " << e.move << ", searched witness " << searched.v << '\n';
  return e.move==searched.v ? 0 : 1;
}
