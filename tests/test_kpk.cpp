#include "kpk.hpp"
#include "movegen.hpp"
#include "search.hpp"
#include <iostream>
#include <string>
#include <vector>
#include <cstdlib>
using namespace bt;
static int fails=0;
void check(bool ok,const char* message){if(!ok){++fails;std::cerr<<"FAIL "<<message<<"\n";}}
std::string fen(int k,int p,int d,bool stm,bool flip=false,int clock=0){
  char b[64];for(char& c:b)c=' ';
  int mask=flip?56:0;b[k^mask]=flip?'k':'K';b[p^mask]=flip?'p':'P';b[d^mask]=flip?'K':'k';
  std::string f;
  for(int rank=7;rank>=0;--rank){int empty=0;for(int file=0;file<8;++file){char c=b[rank*8+file];if(c==' '){++empty;continue;}if(empty){f+=char('0'+empty);empty=0;}f+=c;}if(empty)f+=char('0'+empty);if(rank)f+='/';}
  return f+((stm^flip)?" w - - ":" b - - ")+std::to_string(clock)+" 1";
}
int main(){
  auto s=kpk::stats();check(s.valid==331352&&s.wins==222564&&s.max_distance==38,"exhaustive graph counts");
  std::size_t n=0,terminal=0,selected=0;
  // Validate all graph states against the production legal move generator;
  // WDL and conversion distance must agree with the actual selected move.
  for(int p=8;p<56;++p)for(int k=0;k<64;++k)for(int d=0;d<64;++d)for(int t=0;t<2;++t) {
    auto r=kpk::query(k,p,d,t);
    if(!r.valid)continue;
    ++n;
    for(bool flip:{false,true}){
      Position pos;if(!pos.set_fen(fen(k,p,d,t,flip))){check(false,"valid state rejected by FEN");return 1;}
      auto z=kpk::probe(pos);if(!z.valid||z.win!=r.win||z.distance!=r.distance){check(false,"color reflection");return 1;}
      MoveList l;generate_legal(pos,l);auto choice=kpk::pick(pos);
      if(!l.n){if(choice.valid){check(false,"terminal root returned move");return 1;}++terminal;continue;}
      int expect=r.win?(t?1:-1):0;bool legal=false;for(Move m:l)if(m==choice.move)legal=true;
      if(!choice.valid||!legal||choice.wdl!=expect||(r.win&&choice.distance!=r.distance)){
        std::cerr<<pos.fen()<<" expected "<<expect<<" distance "<<r.distance<<" got "<<choice.wdl<<" "<<choice.distance<<"\n";return 1;
      }
      ++selected;
    }
  }
  std::cout<<"Graph states="<<n<<", both-color legal root selections="<<selected<<", terminal="<<terminal<<"\n";
  Position p;
  check(p.set_fen("8/4P1k1/4K3/8/8/8/8/8 w - - 0 1"),"promotion FEN");
  auto win=kpk::pick(p);check(win.valid&&win.wdl==1&&win.move.is_promo(),"winning promotion selected");
  MoveList root;generate_legal(p,root);Move minor;for(Move m:root)if(m.is_promo()&&m.promo_type()==KNIGHT)minor=m;
  check(minor!=Move(),"underpromotion exists");auto forced=kpk::pick(p,{minor});check(forced.valid&&forced.wdl==0&&forced.move==minor,"restricted underpromotion draws");
  auto search=std::make_unique<Search>(1);search->params.kpk_bitbase=1;search->apply_params();Limits lim;lim.nodes=1;
  auto result=search->run(p,{},lim);check(result.best==win.move&&result.score>20000&&result.score<VALUE_MATE_BOUND,"search root oracle returns WDL not mate");
  search->clear();lim.searchmoves={minor};result=search->run(p,{},lim);check(result.best==minor&&result.score==0,"searchmoves restriction");
  check(p.set_fen("8/4P1k1/4K3/8/8/8/8/8 w - - 99 1"),"rule50 FEN");
  check(!kpk::pick(p).valid,"conservative rule50 guard");
  check(p.set_fen("7k/8/8/8/8/8/P7/K7 w - - 0 1"),"other KPK");
  auto mirrored=kpk::probe(p);check(mirrored.valid,"KPK recognized");
  check(p.set_fen(Position::START_FEN)&&!kpk::applicable(p),"middlegame not probed");
  if(fails)return 1;
  std::cout<<"PASS exhaustive root legality, WDL, distance, promotion, restrictions, rule50, color symmetry\n";
}
