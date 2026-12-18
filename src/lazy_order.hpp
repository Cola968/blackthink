#pragma once
#include <utility>

namespace bt {
// Pending entries have optimistic upper-bound scores and a nonzero fallback.
// Resolve only the current maximum, preserving eager selection-sort tie order.
template<class Move, class IsGood>
void pick_deferred(Move* moves, int* scores, int* fallback, int n, int i, IsGood is_good) {
  for (;;) {
    int best=i;
    for(int j=i+1;j<n;++j) if(scores[j]>scores[best]) best=j;
    if(fallback[best]) {
      if(!is_good(moves[best])) scores[best]=fallback[best];
      fallback[best]=0;
      continue;
    }
    std::swap(moves[i],moves[best]);
    std::swap(scores[i],scores[best]);
    std::swap(fallback[i],fallback[best]);
    return;
  }
}
}
