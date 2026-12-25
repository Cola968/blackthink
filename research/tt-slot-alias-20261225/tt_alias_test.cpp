#include "tt.hpp"
#include <iostream>
#include <thread>
#include <atomic>
#include <utility>
#include <stdexcept>
using namespace bt;
void ck(bool b,const char* msg){if(!b)throw std::runtime_error(msg);}
int main(){
 const U64 k=0xf123456789abced0ULL; TTEntry e; Move m(1,18,QUIET);
 TranspositionTable t(1);t.store(k,4,m,79,6,BOUND_EXACT);
 ck(t.probe(k,0,e)&&e.score==79&&e.tt_move()==m,"initial");
 auto shared=t.share();ck(shared.probe(k,63,e)&&e.score==79,"shared read");
 shared.store(k,1,m,99,7,BOUND_EXACT);ck(t.probe(k,0,e)&&e.score==99,"shared write");
 shared.new_search();ck(shared.hashfull()==t.hashfull(),"shared generation");
 shared.resize(2);ck(!shared.probe(k,0,e),"detached empty");ck(t.probe(k,0,e)&&e.score==99,"original alive");
 TranspositionTable c(1);c=t;ck(c.probe(k,0,e)&&e.score==99,"copy assignment");
 TranspositionTable d(std::move(c));ck(d.probe(k,0,e)&&e.score==99,"move construction");c.resize(1);ck(!c.probe(k,0,e),"moved from reset");
 c=std::move(d);ck(c.probe(k,0,e)&&e.score==99,"move assignment");d.resize(1);ck(!d.probe(k,0,e),"move-assigned from reset");
 c=std::move(c);ck(c.probe(k,0,e)&&e.score==99,"self move");
 auto survives=t.share();t.resize(4);ck(survives.probe(k,0,e)&&e.score==99,"owner survives after resize");survives.clear();ck(!c.probe(k,0,e),"clear reaches shared copy");
 std::cout<<"COPY_MOVE_RESIZE_CLEAR passed\n";
 // Two writer/reader aliases exercise the existing relaxed atomic/XOR scheme.
 // Colliding slots have distinct fixed key/clock/score/move signatures; any accepted
 // lookup must contain that key's fixed payload. Both threads share but never resize.
 TranspositionTable a(1), b=a.share();
 U64 keys[2]={0x9a1234567abcdef0ULL,0x2311223344aadef0ULL}; // low 16 bits equal, same 1MB slot
 int scores[2]={-399,735};
 std::atomic<int> bad{0},hits{0};
 auto worker=[&](TranspositionTable& s,int i){
  for(int n=0;n<200000;++n){
   s.store(keys[i],64+i,Move(i,8+i,QUIET),scores[i],10+i,BOUND_EXACT);
   for(int j=0;j<2;++j){TTEntry r;if(s.probe(keys[j],64+j,r)){++hits;
      if(r.score!=scores[j]||r.depth!=10+j||r.tt_move()!=Move(j,8+j,QUIET)||r.halfmove!=64+j||r.bound!=BOUND_EXACT)++bad;}}
  }
 };
 std::thread x(worker,std::ref(a),0), y(worker,std::ref(b),1);x.join();y.join();
 ck(!bad&&hits>0,"shared atomic integrity smoke");
 std::cout<<"ATOMIC_SMOKE operations 1200000 hits "<<hits<<" bad "<<bad<<"\n";
}
