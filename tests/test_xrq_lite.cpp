#include "xrq_lite.hpp"
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include "movegen.hpp"
using namespace bt;using namespace bt::research;
static void check(bool ok,const char* s){if(!ok){std::fprintf(stderr,"FAIL %s\n",s);std::exit(1);}}
static XrqCounts oracle(const Position& p){
 XrqCounts r{};
 for(int c=0;c<2;++c){
  unsigned de=0,at=0;
  for(int q=0;q<64;++q)if(p.pieces(Color(c),QUEEN)&att::bit(q)){
   for(int dx=-1;dx<=1;++dx)for(int dy=-1;dy<=1;++dy){
    if(!dx&&!dy)continue;
    int first=NO_PIECE;
    for(int f=q%8+dx,y=q/8+dy;f>=0&&f<8&&y>=0&&y<8;f+=dx,y+=dy){
     int pc=p.piece_on(y*8+f);if(pc==NO_PIECE)continue;
     if(first==NO_PIECE){first=pc;continue;}
     if(color_of(pc)!=c&&(type_of(pc)==QUEEN||type_of(pc)==(dx&&dy?BISHOP:ROOK))){
      if(color_of(first)==c)++de;else ++at;
     }
     break;
    }
   }
  }
  r.defender[c]=std::min(de,8u);r.attacker[c]=std::min(at,8u);
 }
 return r;
}
static void verify(const Position& p){auto a=xrq_counts(p),b=oracle(p);for(int c=0;c<2;++c)check(a.defender[c]==b.defender[c]&&a.attacker[c]==b.attacker[c],"ray oracle");}
static void test(const char* fen,const char* move=nullptr){
 Position p;check(p.set_fen(fen),"FEN");verify(p);
 auto a=xrq_ids(xrq_counts(p),p.side);
 Undo u;p.make_null(u);verify(p);auto b=xrq_ids(xrq_counts(p),p.side);
 check(a[0]==b[2]-18&&a[1]==b[3]-18&&a[2]==b[0]+18&&a[3]==b[1]+18,"null role swap");
 p.unmake_null(u);verify(p);check(a==xrq_ids(xrq_counts(p),p.side),"undo null");
 if(move){Move m=parse_uci_move(p,move);check(m.v!=0,"legal move");p.make(m,u);verify(p);p.unmake(m,u);verify(p);check(a==xrq_ids(xrq_counts(p),p.side),"undo");}
}
int main(){
 test(Position::START_FEN,"e2e4");
 test("k2r4/8/8/3P4/3Q4/8/8/4K3 w - - 0 1","d5d6");
 test("k2r4/8/8/3p4/3Q4/8/8/4K3 w - - 0 1");
 test("k2r4/8/3N4/3P4/3Q4/8/8/4K3 w - - 0 1");
 test("k2r4/8/8/8/3Q4/8/8/4K3 w - - 0 1");
 test("k7/6b1/8/4P3/3Q4/8/8/4K3 w - - 0 1");
 test("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1","e1g1");
 test("4k3/8/8/3pP3/8/8/3q4/4K3 w - d6 0 1"); // geometry only: may be checked, no EP asserted
 test("4k3/P7/8/8/8/8/8/4K3 w - - 0 1","a7a8q");
 Position p;check(p.set_fen("k2r4/8/8/3P4/3Q4/8/8/4K3 w - - 0 1"),"FEN");check(xrq_ids(xrq_counts(p),p.side)[0]==1,"one queen-side blocker");
 check(p.set_fen("k2r4/8/8/3p4/3Q4/8/8/4K3 w - - 0 1"),"FEN");check(xrq_ids(xrq_counts(p),p.side)[1]==10,"one slider-side blocker");
 check(p.set_fen("k2r4/8/8/8/3Q4/8/8/4K3 w - - 0 1"),"FEN");check(xrq_ids(xrq_counts(p),p.side)[0]==0&&xrq_ids(xrq_counts(p),p.side)[1]==9,"direct ray excluded");
 std::puts("XRQ synthetic ray tests passed");return 0;
}
