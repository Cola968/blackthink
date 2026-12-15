#include "search.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <memory>
#include <vector>
#include <string>
using namespace bt;
// cases.tsv: idx, fen, independent reference move, old256, old512.
int main(int argc,char** argv){
 if(argc!=5){std::cerr<<"usage: trace net H256|H512 cases.tsv out-prefix\n";return 2;}
 std::string err; auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 std::ifstream in(argv[3]);if(!in)return 4;
 std::ofstream out(std::string(argv[4])+".tsv"),ev(std::string(argv[4])+"-events.tsv"),cur(std::string(argv[4])+"-curves.tsv");
 if(!out||!ev||!cur)return 5;
 out<<"net\tidx\tarm\tbudget\ttarget\tbest\tdepth\tscore\tnodes\n";
 ev<<"net\tidx\tarm\tbudget\ttarget\tmove\tdepth\trank\tr\talpha\tbeta\tfirst\tfinal\tfirst_nodes\tnodes\tprefix\tconfirm\tpv\tstopped\n";
 cur<<"net\tidx\tarm\tbudget\ttarget\tinfo\n";
 std::string line;
 while(std::getline(in,line)){
  std::istringstream is(line);std::string idx,fen,target,oldA,oldB;
  std::getline(is,idx,'\t');std::getline(is,fen,'\t');std::getline(is,target,'\t');std::getline(is,oldA,'\t');std::getline(is,oldB,'\t');
  Position p;if(!p.set_fen(fen))return 6;
  Move m=parse_uci_move(p,target);if(m==Move())return 7;
  auto run=[&](std::string arm,int budget,Move force=Move(),int maxdepth=MAX_PLY-1){
   s->clear();s->stop=false;s->diag_root_first=arm=="oracle_first"?m:Move();s->diag_root_no_lmr=arm=="oracle_nolmr"?m:Move();
   const std::string t=argv[2]+std::string("\t")+idx+"\t"+arm+"\t"+std::to_string(budget)+"\t"+target+"\t";
   s->diag_root_event={};
   if(arm!="no_trace")s->diag_root_event=[&](const Search::RootEvent& r){ev<<t<<r.move.str()<<'\t'<<r.depth<<'\t'<<r.rank<<'\t'<<r.reduction<<'\t'<<r.alpha<<'\t'<<r.beta<<'\t'<<r.first_score<<'\t'<<r.final_score<<'\t'<<r.first_nodes<<'\t'<<r.total_nodes<<'\t'<<r.prefix_nodes<<'\t'<<r.confirmed<<'\t'<<r.pv_researched<<'\t'<<r.stopped<<'\n';};
   Limits l;l.nodes=budget;l.move_overhead=0;l.depth=maxdepth;if(force!=Move())l.searchmoves={force};
   auto r=s->run(p,{},l,[&](const std::string& info){cur<<t<<info<<'\n';});
   out<<t<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<std::endl;
   return r;
  };
  auto b=run("no_trace",25000);auto t=run("base",25000);
  if(b.best!=t.best||b.depth!=t.depth||b.score!=t.score||b.nodes!=t.nodes)return 8;
  run("base",100000);run("base",500000);run("base",2000000);
  run("oracle_first",25000);run("oracle_nolmr",25000);
  // Same explicit depth for both forced moves. The cap allows censoring; don't compare incomplete depths.
  const std::string old=std::string(argv[2])=="H256"?oldA:oldB;
  Move o=parse_uci_move(p,old);if(o==Move())return 9;
  run("forced_target",2000000,m,t.depth);run("forced_old",2000000,o,t.depth);
 }
}
