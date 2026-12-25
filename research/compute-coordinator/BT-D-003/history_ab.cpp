#include "search.hpp"
#include "movegen.hpp"
#include <iostream>
#include <sstream>
#include <vector>
#include <memory>
#include <algorithm>
using namespace bt;
int main(int argc,char**argv){
 if(argc!=2)return 2;
 std::string err; auto net=nnue::load_file(argv[1],err);if(!net)return 3;
 std::string line;
 while(std::getline(std::cin,line)){
  std::istringstream is(line);int idx;if(!(is>>idx))return 4;
  Position p;std::vector<U64> hist;std::string tok;
  while(is>>tok){auto m=parse_uci_move(p,tok);MoveList ll;generate_legal(p,ll);if(std::find(ll.begin(),ll.end(),m)==ll.end())return 5;hist.push_back(p.key());Undo u;p.make(m,u);}
  for(int mode=0;mode<2;++mode){
   auto s=std::make_unique<Search>(16);s->ev_.set_network(net);s->params.pawn_hist=1;s->params.cont_hist=1;s->params.capt_hist=1;s->params.bad_capt_order=2;s->params.iir=1;s->params.tt_eval=2;s->params.razor=1;s->params.lmr_adapt=1;s->params.lmr_hist=1;s->params.hist_prune=1;s->params.fut_lmr=1;s->params.singular=1;s->apply_params();
   Limits lim;lim.nodes=40000;s->stop=false;
   auto r=s->run(p,mode?hist:std::vector<U64>{},lim);
   MoveList ll;generate_legal(p,ll);
   std::cout<<idx<<'\t'<<mode<<'\t'<<r.nodes<<'\t'<<r.depth<<'\t'<<r.best.str()<<'\t'<<r.score<<'\t'<<(std::find(ll.begin(),ll.end(),r.best)!=ll.end())<<std::endl;
  }
 }
}
