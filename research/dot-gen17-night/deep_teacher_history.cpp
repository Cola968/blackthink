#include "search.hpp"
#include "movegen.hpp"
#include <iostream>
#include <sstream>
#include <vector>
#include <memory>
#include <chrono>
#include <algorithm>
using namespace bt;
int main(int argc,char**argv){
 if(argc!=3)return 2;
 std::string err; auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 7;}
 auto nodes=std::stoull(argv[2]);
 std::string line;std::cout<<"position\tactual_nodes\tdepth\tbestmove\tscore\tsearch_ns\n";
 while(std::getline(std::cin,line)){
  std::istringstream is(line);int idx;if(!(is>>idx))return 3;
  Position p;std::vector<U64> hist;std::string tok;
  while(is>>tok){auto m=parse_uci_move(p,tok);if(m==Move())return 4;MoveList legal;generate_legal(p,legal);if(std::find(legal.begin(),legal.end(),m)==legal.end())return 5;hist.push_back(p.key());Undo u;p.make(m,u);}
  auto s=std::make_unique<Search>(16);s->ev_.set_network(net);s->params.pawn_hist=1;s->params.cont_hist=1;s->params.capt_hist=1;s->params.bad_capt_order=2;s->params.iir=1;s->params.tt_eval=2;s->params.razor=1;s->params.lmr_adapt=1;s->params.lmr_hist=1;s->params.hist_prune=1;s->params.fut_lmr=1;s->params.singular=1;s->apply_params();
  Limits lim;lim.nodes=nodes;s->stop=false;
  auto t=std::chrono::steady_clock::now();auto r=s->run(p,hist,lim);
  auto dt=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-t).count();
  MoveList legal;generate_legal(p,legal);if(std::find(legal.begin(),legal.end(),r.best)==legal.end())return 6;
  std::cout<<idx<<'\t'<<r.nodes<<'\t'<<r.depth<<'\t'<<r.best.str()<<'\t'<<r.score<<'\t'<<dt<<'\n';
 }
}
