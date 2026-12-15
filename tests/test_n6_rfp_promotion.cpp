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
using namespace bt;
int main(int argc,char** argv){
 if(argc!=2)return 2;
 std::string err; auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 Position p;if(!p.set_fen("8/1R6/4N2k/p2p4/P7/7P/1P1p1KP1/4r3 w - - 2 49"))return 4;
 auto evaluate=[&](int d,int a,int b,int mode){
  s->clear();s->stop=false;s->params=SearchParams{};
  s->params.guard_rfp_promo=mode==1;
  if(mode==2)s->params.rfp_max_depth=0;
  s->apply_params();s->pos_=p;s->ev_.reset(p);s->keys_={p.key()};s->root_index_=0;s->limits_=Limits{};s->limits_.infinite=true;s->nodes_=0;s->prepare_clock(false);
  return s->negamax(d,a,b,6);
 };
 for(int d:{1,2,3}){
  int beta=d==1?540:d==2?399:331;
  int red=evaluate(d,beta-1,beta,0),green=evaluate(d,beta-1,beta,1),control=evaluate(d,beta-1,beta,2);
  std::cout<<"depth "<<d<<" red "<<red<<" green "<<green<<" control "<<control<<" beta "<<beta<<"\n";
  if(red<beta||green>=beta||control>=beta||green!=control)return 5;
 }
 if(!p.set_fen("4r3/1R4bk/8/p2p1N2/P7/3p3P/1P4P1/6K1 w - - 0 46"))return 6;
 for(int guard:{0,1}){
  s->clear();s->stop=false;s->params=SearchParams{};s->params.guard_rfp_promo=guard;s->apply_params();
  Limits lim;lim.nodes=25000;lim.move_overhead=0;auto r=s->run(p,{},lim);
  std::cout<<"guard "<<guard<<" root "<<r.best.str()<<" depth "<<r.depth<<" nodes "<<r.nodes<<"\n";
  if(r.best.str()!=(guard?"b7g7":"f5g7"))return 7;
 }
 return 0;
}
