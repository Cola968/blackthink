#include "nnue.hpp"
#include "position.hpp"
#include <array>
#include <algorithm>
#include <cstring>
#include <fstream>
#include <iostream>
#include <stdexcept>
using namespace bt;
int main(int argc,char**argv){if(argc!=4)return 2;std::string err;auto n=nnue::load_file(argv[2],err);if(!n){std::cerr<<err<<'\n';return 3;}std::ifstream in(argv[1]);std::ofstream out(argv[3]);out<<"id\tbucket\tscore\tscalar_score\tstm_low\tstm_high\tnstm_low\tnstm_high\tstm_features\tnstm_features\n";std::string fen;int id=0;while(std::getline(in,fen)){Position p;if(!p.set_fen(fen))throw std::runtime_error("fen");int features[2][64];std::array<int,2> count;std::array<nnue::AlignedPtr<std::int16_t>,2> acc,ref;for(int side=0;side<2;side++){
#ifdef CLAUDE_A2
 count[side]=nnue::active_features(p,side,features[side],n->king_buckets());
#else
 count[side]=nnue::active_features(p,side,features[side],n->king_buckets(),n->mirrored);
#endif
 acc[side]=nnue::aligned_array<std::int16_t>(n->hidden);ref[side]=nnue::aligned_array<std::int16_t>(n->hidden);nnue::refresh(*n,acc[side].get(),features[side],count[side]);nnue::refresh_scalar(*n,ref[side].get(),features[side],count[side]);if(std::memcmp(acc[side].get(),ref[side].get(),2*n->hidden))throw std::runtime_error("scalar/SIMD accumulator mismatch");}
 int s=p.side,o=s^1,b=nnue::output_bucket(p,n->bucket_scheme);auto v=nnue::evaluate(*n,acc[s].get(),acc[o].get(),b);auto z=nnue::evaluate_scalar(*n,ref[s].get(),ref[o].get(),b);if(v!=z)throw std::runtime_error("scalar/SIMD eval mismatch");out<<id++<<'\t'<<b<<'\t'<<v<<'\t'<<z;for(int t:{s,o}){int low=0,high=0;for(int j=0;j<n->hidden;j++){low+=acc[t][j]<=0;high+=acc[t][j]>=nnue::QA;}out<<'\t'<<low<<'\t'<<high;}for(int t:{s,o}){out<<'\t';for(int j=0;j<count[t];j++)out<<(j?",":"")<<features[t][j];}out<<'\n';}return id==704?0:4;}
