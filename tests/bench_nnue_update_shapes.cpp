// Kernel microbenchmark with differential tests for every FeatureDelta shape.
// The weights and accumulators are fixtures, not a trained network.
#include "nnue_testutil.hpp"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <array>
using namespace bt;
int main(int argc,char**argv){
  if(!nnue::avx2_supported()){std::puts("SKIP: no SIMD");return 77;}
  const int count=argc>1?std::atoi(argv[1]):500000;
  if(count<1)return 2;
  for(int h:{128,256,512}){
    auto n=testutil::make_network(h,999,1);
    auto p=nnue::aligned_array<std::int16_t>(h),a=nnue::aligned_array<std::int16_t>(h),b=nnue::aligned_array<std::int16_t>(h);
    testutil::Rng rng(101+h);
    std::array<nnue::FeatureDelta,256> ds;
    for(int ns=0;ns<=2;++ns)for(int na=0;na<=2;++na){
      for(int rep=0;rep<1000;++rep){
        nnue::FeatureDelta d;
        d.n_sub=ns;d.n_add=na;
        for(int i=0;i<2;++i){d.sub[i]=rng.range(0,n.num_features-1);d.add[i]=rng.range(0,n.num_features-1);}
        for(int i=0;i<h;++i)p[i]=std::int16_t(rng.range(-32768,32767));
        nnue::update_scalar(n,a.get(),p.get(),d);
        nnue::update_avx2(n,b.get(),p.get(),d);
        if(std::memcmp(a.get(),b.get(),h*sizeof(std::int16_t))!=0){std::puts("MISMATCH");return 1;}
      }
    }
    for(auto shape : {std::pair{1,1},std::pair{2,1},std::pair{2,2}}){
      for(auto& d:ds){
        d.n_sub=shape.first;d.n_add=shape.second;
        for(int i=0;i<2;++i){d.sub[i]=rng.range(0,n.num_features-1);d.add[i]=rng.range(0,n.num_features-1);}
      }
      std::int64_t check=0;
      auto start=std::chrono::steady_clock::now();
      for(int i=0;i<count;++i){
        nnue::update_avx2(n,b.get(),p.get(),ds[i&255]);
        check+=b[i&(h-1)];
      }
      auto secs=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
      std::printf("RATE %d %d %d %d %.9f %lld\n",h,shape.first,shape.second,count,secs,(long long)check);
    }
  }
  std::puts("OK: 27000 differential vector cases");
}
