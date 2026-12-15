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
int main(){
 auto s=std::make_unique<Search>(16);Position p;
 if(!p.set_fen("7k/8/8/8/8/8/R7/K7 w - - 0 1"))return 2;
 auto eval=[&](int flag,bool seed){s->clear();s->stop=false;s->pos_=p;s->ev_.reset(p);s->keys_={p.key()};s->root_index_=0;s->limits_=Limits{};s->limits_.infinite=true;s->nodes_=0;s->prepare_clock(false);s->params.diag_no_ttcut=flag;if(seed)s->tt.store(p.key(),p.halfmove,Move(),1234,1,BOUND_EXACT);return s->qsearch(-VALUE_INF,VALUE_INF,0);};
 const int cold=eval(0,false),enabled=eval(0,true),disabled=eval(1,true);
 std::cout<<"cold="<<cold<<" enabled="<<enabled<<" disabled="<<disabled<<'\n';
 return !(cold!=1234 && enabled==1234 && disabled==cold);
}
