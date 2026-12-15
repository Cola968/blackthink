#include "kpk.hpp"
#include <iostream>
int main(){auto s=bt::kpk::stats();std::cerr<<s.valid<<" valid "<<s.wins<<" wins max "<<s.max_distance<<"\n";
 for(int p=8;p<56;++p)for(int k=0;k<64;++k)for(int d=0;d<64;++d)for(int t=0;t<2;++t) {
  auto r=bt::kpk::query(k,p,d,t);if(r.valid)std::cout<<p<<" "<<k<<" "<<d<<" "<<t<<" "<<r.win<<" "<<r.distance<<"\n";
 }
}
