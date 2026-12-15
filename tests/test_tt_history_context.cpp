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
 Position p; if(!p.set_fen("8/8/8/8/8/8/K1k5/1r6 b - - 0 1"))return 2;
 std::vector<U64> path{p.key()};
 for(std::string mv:{"b1b2","a2a1","b2b1"}){Move m=parse_uci_move(p,mv);if(m==Move())return 3;Undo u;p.make(m,u);path.push_back(p.key());}
 Position coldpos; if(!coldpos.set_fen("8/8/8/8/8/1r6/K1k5/8 b - - 0 1"))return 8;
 std::vector<U64> coldpath{coldpos.key()};
 for(std::string mv:{"b3b2","a2a1","b2b1"}){Move m=parse_uci_move(coldpos,mv);if(m==Move())return 9;Undo u;coldpos.make(m,u);coldpath.push_back(coldpos.key());}
 if(coldpos.fen()!=p.fen() || coldpath==path)return 10;
 MoveList l;generate_legal(p,l);if(l.n!=1||l.m[0].str()!="a1a2")return 4;
 auto setup=[&](const std::vector<U64>& keys){s->stop=false;s->pos_=p;s->ev_.reset(p);s->keys_=keys;s->root_index_=0;s->limits_=Limits{};s->limits_.infinite=true;s->nodes_=0;s->prepare_clock(false);};
 bool ok=true;
 for(bool q:{false,true}){
  auto eval=[&](const std::vector<U64>& k,int a,int b){setup(k);return q?s->qsearch(a,b,3):s->negamax(1,a,b,3);};
  s->clear();const int h=eval(path,-VALUE_INF,VALUE_INF);const int fresh_after=eval(coldpath,-1,0);
  s->clear();const int fresh=eval(coldpath,-VALUE_INF,VALUE_INF);const int history_after=eval(path,-1,0);
  s->clear();const int cold=eval(coldpath,-1,0);s->clear();const int hcold=eval(path,-1,0);
  std::cout<<(q?"Q":"MAIN")<<" history="<<h<<" fresh_after="<<fresh_after<<" fresh="<<fresh<<" history_after="<<history_after<<" cold="<<cold<<" hcold="<<hcold<<'\n';
  ok &= h==0 && fresh<0 && cold<0 && fresh_after<0 && history_after==0 && hcold==0;
 }
 return !ok;
}
