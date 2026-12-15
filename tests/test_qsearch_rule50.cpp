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
 auto s=std::make_unique<Search>(16);
 auto eval=[&](const char* fen,int a,int b){Position p;if(!p.set_fen(fen))return -99999;s->clear();s->stop=false;s->pos_=p;s->ev_.reset(p);s->keys_={p.key()};s->root_index_=0;s->limits_=Limits{};s->limits_.infinite=true;s->nodes_=0;s->prepare_clock(false);return s->qsearch(a,b,0);};
 const int draw=eval("7k/8/8/8/8/8/R7/K7 w - - 99 50",-VALUE_INF,VALUE_INF);
 const int bound=eval("7k/8/8/8/8/8/R7/K7 w - - 99 50",99,100);
 const int pawn=eval("7k/8/8/8/8/8/RP6/K7 w - - 99 50",-VALUE_INF,VALUE_INF);
 const int mate=eval("7k/8/6K1/8/8/8/8/R7 w - - 99 50",-VALUE_INF,VALUE_INF);
 std::cout<<"draw="<<draw<<" bound="<<bound<<" pawn="<<pawn<<" mate="<<mate<<'\n';
 return !(draw==0 && bound==0 && pawn>0 && mate==VALUE_MATE-1);
}
