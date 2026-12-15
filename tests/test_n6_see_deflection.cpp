#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <functional>
#include <memory>
#include <string>
#include <vector>
#include <iostream>
#define private public
#include "search.hpp"
#undef private
#include "see.hpp"
#include "eval.hpp"
using namespace bt;
int main(int argc,char** argv){
 if(argc!=2)return 2;
 std::string err; auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 Position p;p.set_fen("r5k1/1p2pp1p/1p2b1p1/8/4P3/1Nr2PP1/RKP3BP/7R b - - 0 20");
 Move m=parse_uci_move(p,"c3c2");
 if(m==Move()||see_value(p,m)!=-400)return 4;
 auto q=[&](int guard, bool nosee,int a,int b){
  s->clear();s->stop=false;s->pos_=p;s->ev_.reset(p);s->keys_={p.key()};s->root_index_=0;s->limits_=Limits{};s->limits_.infinite=true;s->nodes_=0;s->prepare_clock(false);
  s->diag_qsee_deflect=guard==1; s->params.guard_qsee_king_deflection=guard==2; s->diag_no_qsee=nosee;
  return s->qsearch(a,b,4);
 };
 int red=q(0,false,-40,154),green=q(1,false,-40,154),strict=q(2,false,-40,154),control=q(0,true,-40,154);
 int redfull=q(0,false,-VALUE_INF,VALUE_INF),greenfull=q(1,false,-VALUE_INF,VALUE_INF),strictfull=q(2,false,-VALUE_INF,VALUE_INF),controlfull=q(0,true,-VALUE_INF,VALUE_INF);
 std::cout<<"RED "<<red<<" GREEN "<<green<<" STRICT "<<strict<<" NOSEE "<<control<<"\n";
 std::cout<<"FULL RED "<<redfull<<" GREEN "<<greenfull<<" STRICT "<<strictfull<<" NOSEE "<<controlfull<<"\n";
 if(red>=-40 || green<154 || control<154 || greenfull!=controlfull || strict<154 || strictfull!=controlfull) return 5;
 Position root;root.set_fen("r2r2k1/1p2pp1p/1p2b1p1/8/4P3/1NP2PP1/nKP3BP/3R3R b - - 1 18");
 for(int guard:{0,1,2}){
  s->clear();s->stop=false;s->diag_no_qsee=false;s->diag_qsee_deflect=guard==1; s->params.guard_qsee_king_deflection=guard==2;
  Limits lim;lim.nodes=25000;lim.move_overhead=0;auto r=s->run(root,{},lim);
  std::cout<<(guard==2?"STRICT":guard?"GREEN":"RED")<<" ROOT "<<r.best.str()<<" "<<r.depth<<" "<<r.score<<" "<<r.nodes<<"\n";
  if(guard && r.best.str()!="d8c8")return 6;
  if(!guard && r.best.str()=="d8c8")return 7;
 }
 return 0;
}
