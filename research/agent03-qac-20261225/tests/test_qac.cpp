#include "search.hpp"
#include <cstdlib>
#include <iostream>
#include <array>
using namespace bt;
static int checks=0;
static void check(bool b,const char* label){if(!b){std::cerr<<"FAIL "<<label<<"\n";std::exit(1);}++checks;}
int main(){
  Position p;
  check(p.set_fen("4k3/8/8/3n4/8/2R5/8/4K3 w - - 0 1"),"FEN");
  detail::QuietAttackCache cache;
  auto sq=[](char f,int r){return (r-1)*8+f-'a';};
  const int c3=sq('c',3),e3=sq('e',3),c4=sq('c',4),a3=sq('a',3);
  check(cache.context(p,Move(c3,e3,QUIET))==3,"both attacked");
  check(cache.context(p,Move(c3,c4,QUIET))==2,"from attacked");
  check(cache.context(p,Move(a3,e3,QUIET))==1,"destination attacked");
  check(cache.context(p,Move(a3,c4,QUIET))==0,"neither attacked");
  const auto q=cache.queried;
  check(cache.context(p,Move(c3,c4,QUIET))==2 && cache.queried==q,"repeat cache stable");
  for(int s=0;s<64;++s)check(cache.get(p,s)==p.attacked(s,~p.side),"cached query equals engine geometric attack");
  check(cache.queried==~U64(0),"all squares cached");
  Position pinned;
  check(pinned.set_fen("4k3/4n3/8/8/8/8/8/K3R3 w - - 0 1"),"pinned FEN");
  detail::QuietAttackCache pin_cache;
  check(pin_cache.get(pinned,sq('d',5)),"pinned enemy knight pseudo attacks");
  check(pin_cache.get(pinned,sq('f',5)),"pinned enemy knight pseudo attacks second");
  Position rook;
  check(rook.set_fen("4k3/8/8/3r4/8/3P4/8/4K3 w - - 0 1"),"slider blocker FEN");
  detail::QuietAttackCache ray;
  check(ray.get(rook,sq('d',3)),"blocked first target attacked");
  check(!ray.get(rook,sq('d',2)),"square beyond blocker not attacked");
  std::array<unsigned char,detail::QUIET_ATTACK_HISTORY_SIZE> seen{};
  for(int side=0;side<2;++side)for(int c=0;c<4;++c)
    for(int f=0;f<64;++f)for(int t=0;t<64;++t){
      const size_t i=detail::quiet_attack_index(Color(side),c,Move(f,t,QUIET));
      check(i<seen.size()&&!seen[i],"side/context/from/to unique slot");seen[i]=1;
    }
  const int limit=16384;
  for(int initial : {-limit,-100,0,100,limit})for(int bonus : {-1700,-90,90,1700}){
    int h=initial; for(int j=0;j<99;++j){int next=detail::bounded_history_update(h,bonus,limit);
      check(next>=-limit&&next<=limit,"bounded gravity");
      check(bonus>0?next>=h:next<=h,"update sign");
      h=next;
    }
  }
  std::array<int16_t,detail::QUIET_ATTACK_HISTORY_SIZE> tab{};
  const auto m=Move(c3,e3,QUIET);
  const auto slotB=detail::quiet_attack_index(BLACK,3,m);
  const auto slotW=detail::quiet_attack_index(WHITE,3,m);
  tab[slotW]=int16_t(detail::bounded_history_update(tab[slotW],1700,limit));
  check(tab[slotW]/4==425 && tab[slotB]==0,"learned residual color isolation");
  check(tab[detail::quiet_attack_index(WHITE,2,m)]==0,"same move other context unaffected");
  check(SearchParams{}.quiet_attack_context==0,"default off");
  check(detail::QUIET_ATTACK_HISTORY_SIZE*sizeof(int16_t)==65536,"64 KiB");
  std::cout<<"PASS "<<checks<<" synthetic checks; four contexts, pinned geometry, blockers, index bijection, bounded updates, default-off\n";
}
