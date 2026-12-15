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
 Position p;p.set_fen("8/1R6/4N2k/p2p4/P7/7P/1P1p1KP1/4r3 w - - 2 49");
 Position pp=p;Undo u;pp.make_null(u);MoveList list;generate_legal_tactical(pp,list);
 for(Move m:list)if(m.is_promo())std::cout<<"after pass "<<m.str()<<" see "<<see_value(pp,m)<<"\n";
 for(int d:{1,2,3}){
  int alpha=d==1?539:d==2?398:330;int beta=alpha+1;
  for(int mode=0;mode<4;++mode){
   s->clear();s->stop=false;s->params=SearchParams{};if(mode==1 || mode==2)s->params.rfp_max_depth=0; if(mode==3)s->params.guard_rfp_promo=1;
   s->apply_params();s->pos_=p;s->ev_.reset(p);s->keys_={p.key()};s->root_index_=0;s->limits_=Limits{};s->limits_.infinite=true;s->nodes_=0;s->prepare_clock(false);
   const int a=mode==2?-VALUE_INF:alpha,b=mode==2?VALUE_INF:beta;
   int v=s->negamax(d,a,b,6);
   std::cout<<"depth "<<d<<" mode "<<mode<<" static "<<s->ev_.evaluate(p)<<" score "<<v<<" window "<<a<<" "<<b<<" nodes "<<s->nodes_<<"\n";
  }
 }
}
