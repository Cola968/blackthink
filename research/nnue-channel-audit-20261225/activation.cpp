#include "evaluator.hpp"
#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace bt;
int main(int argc,char**argv){
 if(argc!=5)return 2;
 std::string err; auto net=nnue::load_file(argv[2],err);
 if(!net||net->hidden!=512||net->arch!=2||net->bucket_scheme!=1||net->mirrored)throw std::runtime_error("wrong actual Gen13: "+err);
 if(!nnue::avx2_supported())throw std::runtime_error("no AVX2");
 std::ifstream in(argv[1]);std::ofstream meta(argv[3]),raw(argv[4],std::ios::binary);
 if(!in||!meta||!raw)throw std::runtime_error("I/O");
 meta<<"id\tbucket\tscore\twhite_features\tblack_features\n";
 alignas(64) std::int16_t a[2][512],v[512];std::string line;int idx=0;
 while(std::getline(in,line)){
  Position p;if(!p.set_fen(line))throw std::runtime_error("FEN");
  int count[2]{};
  for(int s=0;s<2;++s){
    int features[64];count[s]=nnue::active_features(p,s,features,net->king_buckets(),net->mirrored);
    if(count[s]<2||count[s]>32)throw std::runtime_error("feature count");
    nnue::refresh_scalar(*net,a[s],features,count[s]);nnue::refresh_avx2(*net,v,features,count[s]);
    for(int k=0;k<512;++k){
     int wide=net->l0b[k];
     for(int j=0;j<count[s];++j)wide+=net->l0w[std::size_t(features[j])*512+k];
     if(wide!=a[s][k]||v[k]!=a[s][k])throw std::runtime_error("wide/scalar/AVX2 mismatch");
    }
  }
  int b=nnue::output_bucket(p,net->bucket_scheme),stm=p.side;
  int ref=nnue::evaluate_scalar(*net,a[stm],a[stm^1],b),simd=nnue::evaluate_avx2(*net,a[stm],a[stm^1],b);
  Evaluator e;e.set_network(net);e.reset(p);
  if(ref!=simd||ref!=e.evaluate(p))throw std::runtime_error("score mismatch");
  meta<<idx++<<'\t'<<b<<'\t'<<ref<<'\t'<<count[0]<<'\t'<<count[1]<<'\n';
  raw.write(reinterpret_cast<const char*>(a[stm]),sizeof(a[stm]));raw.write(reinterpret_cast<const char*>(a[stm^1]),sizeof(a[0]));
 }
 if(!in.eof()||!meta||!raw||!idx)return 3;
 std::cout<<"exact wide/scalar/AVX2/evaluator parity "<<idx<<" positions\n";
}
