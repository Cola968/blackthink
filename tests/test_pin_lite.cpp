#include "pin_lite.hpp"
#include "movegen.hpp"
#include <cstdio>
#include <cstdlib>
#include <algorithm>
using namespace bt;using namespace bt::research;
static void check(bool ok,const char* s){if(!ok){std::fprintf(stderr,"FAIL %s\n",s);std::exit(1);}}
static PinCounts oracle(const Position& p){
 PinCounts r{};
 for(int c=0;c<2;++c){
  int k=p.king_sq(Color(c));
  for(int dx=-1;dx<=1;++dx)for(int dy=-1;dy<=1;++dy){
   if(!dx&&!dy)continue;
   int ally=-1;
   for(int f=k%8+dx,y=k/8+dy;f>=0&&f<8&&y>=0&&y<8;f+=dx,y+=dy){
    int q=p.piece_on(y*8+f);if(q==NO_PIECE)continue;
    if(ally<0){
     if(color_of(q)!=c)break;
     ally=q;continue;
    }
    if(color_of(q)!=c&&(type_of(q)==QUEEN||type_of(q)==(dx&&dy?BISHOP:ROOK))){
      auto t=type_of(ally);if(t==PAWN)++r.pawn[c];else if(t==KNIGHT||t==BISHOP)++r.minor[c];else if(t==ROOK||t==QUEEN)++r.major[c];
    }
    break;
   }
  }
 }
 return r;
}
static void verify(const Position& p){auto a=pin_counts(p),b=oracle(p);for(int c=0;c<2;++c)check(a.pawn[c]==b.pawn[c]&&a.minor[c]==b.minor[c]&&a.major[c]==b.major[c],"ray oracle");}
static void test(const char* fen,const char* move=nullptr){
 Position p;check(p.set_fen(fen),"FEN");verify(p);
 auto a=pin_ids(pin_counts(p),p.side);
 Undo u;p.make_null(u);verify(p);auto b=pin_ids(pin_counts(p),p.side);
 for(int j=0;j<3;++j)check(a[j]==b[j+3]-27&&a[j+3]==b[j]+27,"null role swap");
 p.unmake_null(u);verify(p);check(a==pin_ids(pin_counts(p),p.side),"undo null");
 if(move){Move m=parse_uci_move(p,move);check(m.v!=0,"legal move");p.make(m,u);verify(p);p.unmake(m,u);verify(p);check(a==pin_ids(pin_counts(p),p.side),"undo");}
}
int main(){
 test(Position::START_FEN,"e2e4");
 test("k7/8/8/8/8/2b5/3P4/4K3 w - - 0 1");
 test("k3r3/8/8/8/8/8/4N3/4K3 w - - 0 1");
 test("k3r3/8/8/8/8/4P3/4N3/4K3 w - - 0 1");
 test("k3r3/8/8/8/8/8/4R3/4K3 w - - 0 1");
 test("4k3/3p4/2B5/8/8/8/8/K7 b - - 0 1");
 test("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1","e1g1");
 test("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1","e5d6");
 test("4k3/P7/8/8/8/8/8/4K3 w - - 0 1","a7a8n");
 Position p;check(p.set_fen("k3r3/8/8/8/8/8/4N3/4K3 w - - 0 1"),"FEN");check(pin_ids(pin_counts(p),p.side)[1]==10,"one pinned minor");
 std::puts("PIN synthetic ray tests passed");return 0;
}
