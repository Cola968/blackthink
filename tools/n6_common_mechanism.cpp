#include "search.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <memory>
#include <string>
using namespace bt;
// One-factor forced-root comparisons at the original 25k completed depth.
// No release settings change; only this offline runner can enable diagnostics.
int main(int argc,char** argv){
 if(argc!=4)return 2;
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 std::ifstream in(argv[3]);if(!in)return 4;
 std::cout<<"net\tidx\tmove\tarm\tdepth\tscore\tnodes\tpv\n";
 std::string l;
 while(std::getline(in,l)){
  std::istringstream is(l);std::string idx,fen,move,dep;
  for(auto p:{&idx,&fen,&move,&dep})std::getline(is,*p,'\t');
  Position p;if(!p.set_fen(fen))return 5;
  Move m=parse_uci_move(p,move);if(m==Move())return 6;
  for(const std::string arm:{"base","no_rfp","no_nmp","no_lmr","no_futility","no_mainsee","no_maintt","no_qtt","no_qsee","no_asp","single_depth"}){
   s->clear();s->stop=false;s->params=SearchParams{};
   s->diag_no_qtt=arm=="no_qtt";s->diag_no_qsee=arm=="no_qsee";s->diag_no_asp=arm=="no_asp";s->diag_single_depth=arm=="single_depth";
   if(arm=="no_rfp")s->params.rfp_max_depth=0;
   if(arm=="no_nmp")s->params.nmp_min_depth=MAX_PLY;
   if(arm=="no_lmr")s->params.diag_no_lmr=1;
   if(arm=="no_futility")s->params.futility=0;
   if(arm=="no_mainsee")s->params.see_prune=0;
   if(arm=="no_maintt")s->params.diag_no_ttcut=1;
   s->apply_params();
   Limits lim;lim.depth=std::stoi(dep);lim.nodes=2000000;lim.move_overhead=0;lim.searchmoves={m};
   auto r=s->run(p,{},lim);
   std::cout<<argv[2]<<'\t'<<idx<<'\t'<<move<<'\t'<<arm<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<'\t';
   for(Move m:r.pv)std::cout<<m.str()<<' ';std::cout<<std::endl;
  }
 }
}
