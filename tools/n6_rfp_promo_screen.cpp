#include "search.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <memory>
#include <string>
using namespace bt;
// Free-root one-factor interventions at the original 25k node budget.
// No release settings change; only this offline runner can enable diagnostics.
int main(int argc,char** argv){
 if(argc!=4 && argc!=5 && argc!=6)return 2;
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 std::ifstream in(argv[3]);if(!in)return 4;
 std::cout<<"net\tidx\ttarget\tarm\tbest\tdepth\tscore\tnodes\tpv\n";
 std::string l;
 while(std::getline(in,l)){
  std::istringstream is(l);std::string idx,fen,move,oldA,oldB;
  for(auto p:{&idx,&fen,&move,&oldA,&oldB})std::getline(is,*p,'\t');
  Position p;if(!p.set_fen(fen))return 5;
  Move m=parse_uci_move(p,move);if(m==Move())return 6;
  for(const std::string arm:{"base","promo_guard","strict","promo_and_see","mate2_guard","promo_mate2"}){
   if(argc>=5 && arm!=argv[4])continue;
   s->clear();s->stop=false;s->params=SearchParams{};
   s->diag_no_qtt=arm=="no_qtt";s->diag_no_qsee=arm=="no_qsee";s->diag_no_asp=arm=="no_asp";s->diag_single_depth=arm=="single_depth";
   if(arm=="no_rfp")s->params.rfp_max_depth=0;
   if(arm=="no_nmp")s->params.nmp_min_depth=MAX_PLY;
   if(arm=="no_lmr")s->params.diag_no_lmr=1;
   if(arm=="no_futility")s->params.futility=0;
   if(arm=="no_mainsee")s->params.see_prune=0;
   if(arm=="no_maintt")s->params.diag_no_ttcut=1;
   s->diag_qsee_checks=arm=="qchecks";
   s->diag_qsee_deflect=arm=="deflect";
   s->params.guard_qsee_king_deflection=arm=="strict"||arm=="promo_and_see";
   s->params.guard_rfp_promo=arm=="promo_guard"||arm=="promo_and_see"||arm=="promo_mate2";
   s->params.guard_mainsee_mate2=arm=="mate2_guard"||arm=="promo_mate2";
   s->diag_qsee_margin=arm=="qmargin50"?50:arm=="qmargin100"?100:arm=="qmargin200"?200:0;
   if(arm=="main_margin150"){s->params.see_c=s->params.see_c*3/2;s->params.see_q=s->params.see_q*3/2;}
   if(arm=="main_margin200"){s->params.see_c*=2;s->params.see_q*=2;}
   s->apply_params();
   Limits lim;lim.nodes=25000;lim.move_overhead=0;
   if(argc==6){lim.depth=std::stoi(argv[5]);lim.nodes=2000000;lim.searchmoves={m};}
   auto r=s->run(p,{},lim);
   std::cout<<argv[2]<<'\t'<<idx<<'\t'<<move<<'\t'<<arm<<'\t'<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<'\t';
   for(Move m:r.pv)std::cout<<m.str()<<' ';std::cout<<std::endl;
  }
 }
}
