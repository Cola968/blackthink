#include "nnue.hpp"
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <limits>
#include <random>
#include <stdexcept>
using namespace bt::nnue;
int main(int argc, char** argv) {
  if(argc!=2) return 2;
  int mode=std::stoi(argv[1]);
  if(mode<0 || mode>3) return 2;
  int ks[]={10000,9334,10713,10000}, os[]={0,-239000,256000,256000};
  std::mt19937 rng(20261225);
  int cases=0,lo=0,hi=0,inside=0;
  for(int h:{16,32,256,512}) {
    Network n; n.hidden=h;
    n.l1w=aligned_array<int16_t>(BUCKETS*2*h);
    n.l1b=aligned_array<int32_t>(BUCKETS);
    auto s=aligned_array<int16_t>(h),o=aligned_array<int16_t>(h);
    for(int q=0;q<192;q++) {
      int b=q%BUCKETS;
      for(int i=0;i<2*h;i++) n.l1w[b*2*h+i]=(q==0?128:q==1?-128:q==2?0:int(rng()%257)-128);
      for(int i=0;i<h;i++){s[i]=(q<2?32767:q==2?-32768:int(rng()%65536)-32768);o[i]=(q<2?32767:q==2?0:int(rng()%65536)-32768);}
      if(q==0 || q==2) n.l1b[b]=std::numeric_limits<int32_t>::max();
      else if(q==1 || q==3)n.l1b[b]=std::numeric_limits<int32_t>::min();
      else if(q<40) { // central near zero; small CP, both signs, many truncation boundaries
        n.l1b[b]=(q-20)*10404 + (q%5-2);
        std::fill_n(n.l1w.get()+b*2*h,2*h,0);
      } else n.l1b[b]=int32_t(rng());
      __int128 T=n.l1b[b];
      for(int i=0;i<h;i++) {int a=std::clamp<int>(s[i],0,QA),z=std::clamp<int>(o[i],0,QA);T+=__int128(a*a)*n.l1w[b*2*h+i]+__int128(z*z)*n.l1w[b*2*h+h+i];}
      const __int128 d=__int128(QA)*QA*QB;
      long long v=static_cast<long long>((__int128(ks[mode])*T*SCALE+__int128(os[mode])*d)/(10000*d));
      int val=std::clamp<long long>(v,-EVAL_LIMIT,EVAL_LIMIT);
      if(val==EVAL_LIMIT)hi++; else if(val==-EVAL_LIMIT)lo++;else inside++;
      int sc=evaluate_scalar(n,s.get(),o.get(),b),av=evaluate_avx2(n,s.get(),o.get(),b),dis=evaluate(n,s.get(),o.get(),b);
      if(sc!=val||av!=val||dis!=val){std::cerr<<"mismatch "<<h<<' '<<q<<' '<<val<<' '<<sc<<' '<<av<<'\n';return 3;}
      cases++;
    }
  }
  if(!lo||!hi||!inside)return 4;
  std::cout<<"EDGE "<<mode<<' '<<cases<<" lower_clip "<<lo<<" upper_clip "<<hi<<" inside "<<inside<<" avx2 "<<avx2_supported()<<'\n';
  return 0;
}
