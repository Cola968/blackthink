#include "position.hpp"
#include "movegen.hpp"
#include <iostream>
#include <random>
#include <array>
#include <cstdlib>
#include <cstdint>
using namespace bt;
namespace bt {
bool see_ge_reference(const Position&,Move,int);
bool see_ge_candidate(const Position&,Move,int);
int see_value_reference(const Position&,Move);
int see_value_candidate(const Position&,Move);
bool pin_reference(const Position&,Color,int,int,U64);
bool pin_candidate(const Position&,Color,int,int,U64);
}
static uint64_t hash=1469598103934665603ULL;
static uint64_t posn=0, moves_n=0, calls=0, values=0, geom=0,pinned=0,cap=0,promos=0,ep=0,castle=0;
static std::mt19937_64 rng(202612251937ULL);
void add(uint64_t x){hash ^= x; hash*=1099511628211ULL;}
[[noreturn]] void fail(const Position& p,const char* why){std::cerr<<"FAIL "<<why<<" "<<p.fen()<<"\n";std::exit(2);}
void compare_pin(const Position&p, Color c,int from,int to,U64 occ){
 bool r=pin_reference(p,c,from,to,occ),t=pin_candidate(p,c,from,to,occ);
 if(r!=t)fail(p,"pin");
 ++geom; pinned+=r;add(r);
}
void compare(Position& p, bool deep){
 ++posn;MoveList list;generate_legal(p,list);
 constexpr std::array<int,14> thresholds{-20000,-1200,-950,-501,-310,-101,-1,0,1,100,310,500,950,20000};
 for(Move m:list){++moves_n;cap+=m.is_capture();promos+=m.is_promo();ep+=m.flags()==EP_CAPTURE;castle+=(m.flags()==KING_CASTLE||m.flags()==QUEEN_CASTLE);
   for(int t:thresholds){bool a=see_ge_reference(p,m,t),b=see_ge_candidate(p,m,t);if(a!=b)fail(p,"see_ge"); ++calls;add(a);}
   if(m.is_capture()||m.is_promo()||deep){int a=see_value_reference(p,m),b=see_value_candidate(p,m);if(a!=b)fail(p,"see_value");++values;add(uint64_t(a));}
 }
 if(deep){
   // Original board with a dynamic subset of occupancy, as during exchange sequences.
   for(Color c:{WHITE,BLACK})for(int from=0;from<64;++from){
     int pc=p.piece_on(from);if(pc==NO_PIECE||color_of(pc)!=c||type_of(pc)==KING)continue;
     U64 occ=p.occupied();
     for(int q=0;q<5;++q){if(q)occ=(p.occupied() & rng()) | (1ULL<<from)|(1ULL<<p.king_sq(c));
       for(int to=0;to<64;++to)compare_pin(p,c,from,to,occ);
     }
   }
 }
}
int main(){
 const char* seedfens[]={
 Position::START_FEN, "7k/R6p/1K3n2/8/7Q/6r1/8/B7 w - - 0 1",
 "4k3/8/8/8/8/8/pR6/1r2K3 w - - 0 1",
 "4k3/8/2p5/3p4/8/4N3/8/4K3 w - - 0 1",
 "4k3/4r3/8/8/8/8/4R3/4K3 w - - 0 1",
 "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
 "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
 "4k3/P7/8/8/8/8/7p/4K3 w - - 0 1",
 "7k/3P4/8/8/8/8/8/4K3 w - - 0 1"};
 for(const char*f:seedfens){Position p;if(!p.set_fen(f))fail(p,"fixture");compare(p,true);}
 for(int game=0;game<84;++game){
  Position p;
  for(int ply=0;ply<80;++ply){
   compare(p,ply%13==0);
   MoveList m;generate_legal(p,m);if(!m.n||p.halfmove>=100||p.insufficient_material())break;
   Move chosen=m.m[rng()%m.n];
   if(rng()%3==0){MoveList caps;for(Move v:m)if(v.is_capture()||v.is_promo())caps.add(v);if(caps.n)chosen=caps.m[rng()%caps.n];}
   Undo u;p.make(chosen,u);
   if(p.compute_key()!=p.key())fail(p,"board key");
  }
 }
 std::cout<<"POSITIONS "<<posn<<" MOVES "<<moves_n<<" CAPTURES "<<cap<<" PROMOTIONS "<<promos<<" EP "<<ep<<" CASTLE "<<castle<<" GE_CALLS "<<calls<<" VALUE_CALLS "<<values<<" PIN_COMPARISONS "<<geom<<" PIN_TRUE "<<pinned<<" FNV "<<std::hex<<hash<<"\n";
 if(pinned==0||promos==0||ep==0||castle==0)return 5;
}
