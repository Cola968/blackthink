#include "lazy_order.hpp"
#include <array>
#include <random>
#include <cstdlib>
#include <algorithm>
#include <iostream>

int main() {
  std::mt19937 rng(12345);
  for (int trial=0; trial<10000; ++trial) {
    constexpr int n=32;
    std::array<int,n> a{}, b{}, eager{}, optimistic{}, pending{};
    std::array<bool,n> good{};
    for(int i=0;i<n;++i) {
      a[i]=b[i]=i;
      optimistic[i]=int(rng()%20)+100;
      good[i]=rng()%2;
      pending[i]=int(rng()%20)+1;
      eager[i]=good[i]?optimistic[i]:pending[i];
    }
    // A guaranteed first move must avoid all expensive capture checks.
    optimistic[0]=eager[0]=10000; pending[0]=0;
    int calls=0;
    for(int i=0;i<n;++i) {
      int best=i;
      for(int j=i+1;j<n;++j) if(eager[j]>eager[best]) best=j;
      std::swap(a[i],a[best]); std::swap(eager[i],eager[best]);
      bt::pick_deferred(b.data(),optimistic.data(),pending.data(),n,i,
        [&](int move){++calls;return good[move];});
      if(a[i]!=b[i] || eager[i]!=optimistic[i] || (i==0 && calls!=0)) {
        std::cerr<<"ordering mismatch "<<trial<<" "<<i<<"\n"; return 1;
      }
    }
  }
  std::cout<<"10000 differential trials passed\n";
}
