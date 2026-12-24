#include "search.hpp"
#include <iostream>
#include <fstream>
#include <memory>
#include <string>
#include <chrono>
#include <algorithm>
using namespace bt;
int main(int argc,char**argv){
 if(argc!=6)return 2;
 std::ifstream in(argv[1]);uint64_t nodes=std::stoull(argv[2]);int id=std::stoi(argv[3]),n=std::stoi(argv[4]);int idx=0;std::string fen,err;
 auto net=nnue::load_file(argv[5],err);if(!net){std::cerr<<err;return 7;}
 std::cout<<"position\tactual_nodes\tdepth\tbestmove\tscore\tsearch_ns\n";
 while(std::getline(in,fen)){
  int i=idx++;if(i%n!=id)continue;
  Position p;if(!p.set_fen(fen))return 2;
  auto s=std::make_unique<Search>(16);s->ev_.set_network(net);s->params.pawn_hist=1;s->params.cont_hist=1;s->params.capt_hist=1;s->params.bad_capt_order=2;s->params.iir=1;s->params.tt_eval=2;s->params.razor=1;s->params.lmr_adapt=1;s->params.lmr_hist=1;s->params.hist_prune=1;s->params.fut_lmr=1;s->params.singular=1;s->apply_params();
  Limits lim;lim.nodes=nodes;s->stop=false;
  auto t=std::chrono::steady_clock::now();auto r=s->run(p,{},lim);
  auto dt=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-t).count();
  MoveList legal;generate_legal(p,legal);
  if(std::find(legal.begin(),legal.end(),r.best)==legal.end())throw std::runtime_error("illegal result");
  std::cout<<i<<'\t'<<r.nodes<<'\t'<<r.depth<<'\t'<<r.best.str()<<'\t'<<r.score<<'\t'<<dt<<'\n';
 }
}
