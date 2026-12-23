#include "nnue.hpp"
#include "nnue_testutil.hpp"
#include "position.hpp"
#include "movegen.hpp"
#include <cstdio>
#include <cstring>
using namespace bt;
int main() {
  testutil::Rng rng(421);
  unsigned count=0;
  if (!nnue::avx2_supported()) return 2;
  for (int h : {16,32,64,128,256,512,768,1024}) {
    auto net=testutil::make_network(h,77+h);
    auto parent=nnue::aligned_array<std::int16_t>(h);
    auto scalar=nnue::aligned_array<std::int16_t>(h);
    auto simd=nnue::aligned_array<std::int16_t>(h);
    for (int ns=0;ns<=2;++ns) for(int na=0;na<=2;++na) for(int i=0;i<1000;++i) {
      nnue::FeatureDelta d;
      d.n_sub=ns; d.n_add=na;
      for(int k=0;k<ns;++k)d.sub[k]=rng.range(0,767);
      for(int k=0;k<na;++k)d.add[k]=rng.range(0,767);
      for(int k=0;k<h;++k)parent[k]=rng.range(-32768,32767);
      nnue::update_scalar(net,scalar.get(),parent.get(),d);
      nnue::update_avx2(net,simd.get(),parent.get(),d);
      if(std::memcmp(scalar.get(),simd.get(),h*2)) return 1;
      ++count;
    }
  }
  std::printf("%u exact accumulator comparisons\n",count);
}
