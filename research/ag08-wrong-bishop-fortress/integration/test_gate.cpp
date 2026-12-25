#include "fortress_draw.hpp"
#include <cassert>
#include <iostream>
using bt::Move; using bt::research::fortress_path_allows;
int main() {
  bool nulls[130]{}; Move exclusions[130]{};
  assert(!fortress_path_allows(0, false, false, false, nulls, exclusions));
  assert(fortress_path_allows(1, false, false, false, nulls, exclusions));
  assert(fortress_path_allows(127, false, false, false, nulls, exclusions));
  assert(!fortress_path_allows(1, true, false, false, nulls, exclusions));
  assert(!fortress_path_allows(1, false, true, false, nulls, exclusions));
  assert(!fortress_path_allows(1, false, false, true, nulls, exclusions));
  for(int at : {0, 1, 3, 5}) {
    nulls[at]=true; assert(!fortress_path_allows(5, false, false, false, nulls, exclusions));
    nulls[at]=false; assert(fortress_path_allows(5, false, false, false, nulls, exclusions));
    exclusions[at]=Move(12,13,bt::QUIET);assert(!fortress_path_allows(5, false, false, false, nulls, exclusions));
    exclusions[at]=Move();assert(fortress_path_allows(5, false, false, false, nulls, exclusions));
  }
  nulls[6]=true;exclusions[6]=Move(12,13,bt::QUIET);
  assert(fortress_path_allows(5,false,false,false,nulls,exclusions));
  std::cout<<"PASS 23 path policy predicates\n";
}
