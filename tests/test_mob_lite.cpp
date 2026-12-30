#include "mob_lite.hpp"
#include "movegen.hpp"
#include <cstdio>
#include <cstdlib>
using namespace bt;using namespace bt::research;
static void check(bool ok,const char* s){if(!ok){std::fprintf(stderr,"FAIL %s\n",s);std::exit(1);}}
static MobCounts oracle(const Position& p){
 MobCounts r{};
 for(int c=0;c<2;++c){
  unsigned n=0;
  for(int s=0;s<64;++s)if(p.pieces(Color(c),BISHOP)&att::bit(s)){
   for(int dx:{-1,1})for(int dy:{-1,1}){
    for(int f=s%8+dx,y=s/8+dy;f>=0&&f<8&&y>=0&&y<8;f+=dx,y+=dy){
     int q=y*8+f;if(p.piece_on(q)!=NO_PIECE)break;
     bool attacked=false;
     for(int ep=0;ep<64;++ep)if(p.pieces(Color(c^1),PAWN)&att::bit(ep))
      attacked |= std::abs(f-ep%8)==1 && y-ep/8==(c==0?-1:1);
     if(!attacked)++n;
    }
   }
  }
  r.bishop[c]=std::min(n,26u);
 }
 return r;
}
static void verify(const Position& p){auto a=mob_counts(p),b=oracle(p);for(int c=0;c<2;++c)check(a.bishop[c]==b.bishop[c],"ray oracle");}
static void test(const char* fen,const char* move=nullptr){
 Position p;check(p.set_fen(fen),"FEN");verify(p);
 auto a=mob_ids(mob_counts(p),p.side);
 Undo u;p.make_null(u);verify(p);auto b=mob_ids(mob_counts(p),p.side);
 check(a[0]==b[1]-27&&a[1]==b[0]+27,"null role swap");
 p.unmake_null(u);verify(p);check(a==mob_ids(mob_counts(p),p.side),"undo null");
 if(move){Move m=parse_uci_move(p,move);check(m.v!=0,"legal move");p.make(m,u);verify(p);p.unmake(m,u);verify(p);check(a==mob_ids(mob_counts(p),p.side),"undo");}
}
int main(){
 test(Position::START_FEN,"e2e4");
 test("k7/8/8/8/3B4/8/8/4K3 w - - 0 1");
 test("k7/8/8/2p5/3B4/4P3/8/4K3 w - - 0 1");
 test("3k4/8/3p4/8/8/2b5/3B4/4K3 w - - 0 1");
 test("4k3/8/3b4/8/8/8/8/7K b - - 0 1");
 test("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1","e1g1");
 test("4k3/8/8/3pP3/8/8/2B5/4K3 w - d6 0 1","e5d6");
 test("4k3/P7/8/8/8/8/8/4K3 w - - 0 1","a7a8b");
 Position p;check(p.set_fen("k7/8/8/8/3B4/8/8/4K3 w - - 0 1"),"FEN");check(mob_ids(mob_counts(p),p.side)[0]==13,"central bishop maximum");
 std::puts("MOB synthetic ray tests passed");return 0;
}
