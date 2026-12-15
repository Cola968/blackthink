#include "evaluator.hpp"
#include "movegen.hpp"
#include "position.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <array>
#include <random>
#include <vector>
#include <string>
using namespace bt;
int main(int argc,char** argv){
 if(argc!=4)return 2;
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 Evaluator ev;ev.set_network(net);Evaluator cold;cold.set_network(net);
 std::mt19937_64 rng(20261215);
 std::ifstream in(argv[2]);if(!in)return 4;
 std::cerr<<"hidden "<<net->hidden<<" avx2 "<<nnue::avx2_supported()<<" simd "<<nnue::simd_enabled()<<"\n";
 std::cout<<"net\tidx\tkind\tmove\tfen\tscore\tscalar\tavx2\trefresh\tacc_ok\n";
 auto emit=[&](Position& p,std::string idx,std::string kind,std::string move){
  std::array<std::int16_t,1024> a{},b{};
  const int stm=p.side,nb=nnue::output_bucket(p,net->bucket_scheme);
  int f[32],n=nnue::active_features(p,stm,f,net->king_buckets());nnue::refresh_scalar(*net,a.data(),f,n);
  n=nnue::active_features(p,stm^1,f,net->king_buckets());nnue::refresh_scalar(*net,b.data(),f,n);
  int value=ev.evaluate(p),scalar=nnue::evaluate_scalar(*net,a.data(),b.data(),nb),avx=nnue::evaluate_avx2(*net,a.data(),b.data(),nb);
  cold.reset(p);int refreshed=cold.evaluate(p);bool ok=ev.top_matches_refresh(p);
  std::cout<<argv[3]<<'\t'<<idx<<'\t'<<kind<<'\t'<<move<<'\t'<<p.fen()<<'\t'<<value<<'\t'<<scalar<<'\t'<<avx<<'\t'<<refreshed<<'\t'<<ok<<'\n';
  if(value!=scalar||value!=avx||value!=refreshed||!ok){std::cerr<<"mismatch "<<idx<<" "<<kind<<" "<<move<<" "<<p.fen()<<"\n";return false;}return true;
 };
 std::string line;int ordinal=0;
 while(std::getline(in,line)){
  std::istringstream is(line);std::string idx,fen;std::getline(is,idx,'\t');std::getline(is,fen,'\t');
  Position p;if(!p.set_fen(fen))return 5;ev.reset(p);
  if(!emit(p,idx,"root","-"))return 6;
  MoveList moves;generate_legal(p,moves);
  for(Move m:moves){Undo u;ev.push(p,m);p.make(m,u);if(!emit(p,idx,"child",m.str()))return 6;p.unmake(m,u);ev.pop();}
  if(!emit(p,idx,"restored","-"))return 6;
  if(!p.in_check()){Undo nu;ev.push_null();p.make_null(nu);if(!emit(p,idx,"null","-"))return 6;p.unmake_null(nu);ev.pop();}
  // Deterministic deep incremental paths with pop, including changing king buckets.
  if(ordinal++%8==0){
   std::vector<std::pair<Move,Undo>> history;
   for(int ply=0;ply<80;++ply){MoveList l;generate_legal(p,l);if(!l.n||p.halfmove>=100||p.insufficient_material())break;Move m=l.m[rng()%l.n];Undo u;ev.push(p,m);p.make(m,u);history.emplace_back(m,u);if(!emit(p,idx,"path",m.str()))return 6;}
   while(!history.empty()){auto [m,u]=history.back();history.pop_back();p.unmake(m,u);ev.pop();if(!emit(p,idx,"unwind",m.str()))return 6;}
  }
 }
}
