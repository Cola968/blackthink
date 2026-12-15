#include "search.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <memory>
#include <string>
using namespace bt;
// One-factor audit of officially adjudicated good-vs-bad move pairs.
// Free 25k and forced equal original completed depth; no release changes.
int main(int argc,char** argv){
 if(argc!=4)return 2;
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 std::ifstream in(argv[2]);if(!in)return 4;
 const std::string mode=argv[3];
 std::cout<<"idx\tgood\tbad\tarm\tmode\tbest\tdepth\tscore\tnodes\tpv\n";
 std::string l;
 while(std::getline(in,l)){
  std::istringstream is(l);std::string idx,fen,good,bad,dep;
  for(auto p:{&idx,&fen,&good,&bad,&dep})std::getline(is,*p,'\t');
  Position p;if(!p.set_fen(fen))return 5;
  Move g=parse_uci_move(p,good),b=parse_uci_move(p,bad);if(g==Move()||b==Move())return 6;
  for(const std::string arm:{"base","no_rfp","no_nmp","no_lmr","no_futility","no_mainsee","no_maintt","no_qtt","no_qsee","no_asp","qchecks","strict_see","rfp_threat_strict","single_depth"}){
   if(mode=="free" && arm=="single_depth")continue;
   for(const auto& target : mode=="free"?std::vector<std::pair<std::string,Move>>{{"free",Move()}}:std::vector<std::pair<std::string,Move>>{{"good",g},{"bad",b}}){
    s->clear();s->stop=false;s->params=SearchParams{};
    s->diag_no_qtt=arm=="no_qtt";s->diag_no_qsee=arm=="no_qsee";s->diag_no_asp=arm=="no_asp";s->diag_single_depth=arm=="single_depth";s->diag_qsee_checks=arm=="qchecks";
    if(arm=="no_rfp")s->params.rfp_max_depth=0;
    if(arm=="no_nmp")s->params.nmp_min_depth=MAX_PLY;
    if(arm=="no_lmr")s->params.diag_no_lmr=1;
    if(arm=="no_futility")s->params.futility=0;
    if(arm=="no_mainsee")s->params.see_prune=0;
    if(arm=="no_maintt")s->params.diag_no_ttcut=1;
    if(arm=="strict_see")s->params.guard_qsee_king_deflection=1;
    if(arm=="rfp_threat_strict")s->params.guard_rfp_threat=2;
    s->apply_params();Limits lim;lim.move_overhead=0;
    if(mode=="free")lim.nodes=25000;else {lim.depth=std::stoi(dep);lim.nodes=2000000;lim.searchmoves={target.second};}
    auto r=s->run(p,{},lim);
    std::cout<<idx<<'\t'<<good<<'\t'<<bad<<'\t'<<arm<<'\t'<<target.first<<'\t'<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<'\t';
    for(auto m:r.pv)std::cout<<m.str()<<' ';std::cout<<std::endl;
   }
  }
 }
}
