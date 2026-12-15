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
int main(int argc,char**argv){
 if(argc!=2)return 2;std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 Position p;if(!p.set_fen("8/7k/6N1/p2p4/P7/7P/1P1p2P1/6K1 w - - 2 50"))return 4;
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 const int alpha=526,beta=527,ply=8,depth=1;
 auto run=[&](int mode, Bound bound=BOUND_UPPER, int cached=529, int cached_depth=1){s->clear();s->params.tt_eval_veto=mode;s->stop=false;s->pos_=p;s->ev_.reset(p);s->keys_={p.key()};s->root_index_=0;s->limits_=Limits{};s->limits_.infinite=true;s->nodes_=0;s->prepare_clock(false);if(bound!=BOUND_NONE)s->tt.store(p.key(),p.halfmove,Move(),score_to_tt(cached,ply),cached_depth,bound);int v=s->negamax(depth,alpha,beta,ply);std::cout<<"mode="<<mode<<" bound="<<int(bound)<<" cached_depth="<<cached_depth<<" raw="<<s->ev_.evaluate(p)<<" value="<<v<<" nodes="<<s->nodes_<<'\n';return v;};
 const int old=run(0),candidate=run(2),decision_only=run(4);
 const int no_entry=run(2,BOUND_NONE), wrong_direction=run(2,BOUND_LOWER,500), too_shallow=run(2,BOUND_UPPER,529,0);
 return !(old>=beta && candidate<beta && decision_only<beta && no_entry>=beta && wrong_direction>=beta && too_shallow>=beta);
}
