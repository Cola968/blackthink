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
using namespace bt;
int main(int argc,char** argv){
 if(argc!=2)return 2;
 std::string err; auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 struct Case{const char* idx;const char* fen;int a,b;};
 for(auto c:{Case{"442","8/3B3p/6pP/4k1K1/2p2n2/P7/1P6/8 b - - 3 50",-51,-50},Case{"466a","3kb2r/2q2p1N/1n1p2pQ/2pB3p/p1PbP3/P5PP/2N2P2/4R1K1 b - - 2 40",-160,-159},Case{"466b","3kb2r/2q2p1N/1n1p2pQ/2pB3p/p1PbP3/P6P/2N2PP1/2R3K1 b - - 15 40",-160,-159},Case{"466c","2kqb2r/5p2/1n1p1Np1/2pBb1Qp/p1P1P3/P3N2P/5PP1/1R4K1 w - - 18 42",158,159},Case{"442b","6B1/7p/4nkpP/8/2p3K1/P7/1P6/8 b - - 7 52",-34,-33}}){
  Position p;if(!p.set_fen(c.fen))return 4;
  for(int mode=0;mode<5;++mode){
   s->clear();s->stop=false;s->params=SearchParams{};if(mode==1 || mode==2)s->params.rfp_max_depth=0; if(mode>=3)s->params.guard_rfp_threat=mode-2;
   s->apply_params();s->pos_=p;s->ev_.reset(p);s->keys_={p.key()};s->root_index_=0;s->limits_=Limits{};s->limits_.infinite=true;s->nodes_=0;s->prepare_clock(false);
   int a=mode==2?-VALUE_INF:c.a,b=mode==2?VALUE_INF:c.b;
   int static_eval=s->ev_.evaluate(p);
   int v=s->negamax(1,a,b,4);
   std::cout<<c.idx<<" mode "<<mode<<" static "<<static_eval<<" score "<<v<<" window "<<a<<" "<<b<<" nodes "<<s->nodes_<<"\n";
  }
  s->clear();s->stop=false;s->params=SearchParams{};s->apply_params();Limits lim;lim.depth=5;lim.nodes=1000000;auto r=s->run(p,{},lim);
  std::cout<<c.idx<<" full depth "<<r.depth<<" score "<<r.score<<" pv ";for(auto m:r.pv)std::cout<<m.str()<<' ';std::cout<<"\n";
 }
}
