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
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 Position p;p.set_fen("r5k1/1p2pp1p/1p2b1p1/8/4P3/1Nr2PP1/RKP3BP/7R b - - 0 20");
 Move m=parse_uci_move(p,"c3c2");if(m==Move())return 4;
 std::cout<<"initial SEE "<<see_value(p,m)<<"\n";
 auto q=[&](Position qpos,int a,int b,bool see,int ply, bool whitelist){
   s->clear();s->stop=false;s->pos_=qpos;s->ev_.reset(qpos);s->keys_={qpos.key()};s->root_index_=0;s->limits_=Limits{};s->limits_.infinite=true;s->nodes_=0;s->prepare_clock(false);
   s->diag_no_qsee=see;
   s->diag_qsee_visit=[&](const Position& x,Move n,int,int,int,int,std::uint64_t){return whitelist && x.key()==p.key() && n==m;};
   int score=s->qsearch(a,b,ply);
   return std::pair{score,s->nodes_};
 };
 for(bool wide:{false,true})for(int mode=0;mode<3;++mode){
  auto [score,nodes]=q(p,wide?-VALUE_INF:-40,wide?VALUE_INF:154,mode==2,4,mode==1);
  std::cout<<"qsearch "<<(wide?"wide":"actual")<<" mode "<<mode<<" score "<<score<<" nodes "<<nodes<<"\n";
 }
 Position c=p;Undo u;c.make(m,u);std::cout<<"after c3c2 "<<c.fen()<<" check="<<c.in_check()<<"\n";
 MoveList replies;generate_legal(c,replies);std::cout<<"legal evasions "<<replies.n<<"\n";
 for(Move r:replies){
  Position cc=c;Undo ur;cc.make(r,ur);
  auto [sc,n]=q(cc,-VALUE_INF,VALUE_INF,false,6,false);
  std::cout<<"reply "<<r.str()<<" root-perspective "<<sc<<" nodes "<<n<<" see "<<see_value(c,r)<<"\n";
 }
 // Independent search of the exact node, plus each root-restricted candidate.
 for(std::string mv:{"","c3c2","c3b3"}){
  for(int d:{1,3,5,7}){
   s->diag_qsee_visit={};s->diag_no_qsee=false;s->clear();s->stop=false;Limits lim;lim.depth=d;lim.nodes=2000000;lim.move_overhead=0;if(!mv.empty())lim.searchmoves={parse_uci_move(p,mv)};
   auto r=s->run(p,{},lim);std::cout<<"depth "<<d<<" forced "<<mv<<" best "<<r.best.str()<<" score "<<r.score<<" nodes "<<r.nodes<<" pv ";
   for(Move z:r.pv)std::cout<<z.str()<<' ';std::cout<<"\n";
  }
 }
}
