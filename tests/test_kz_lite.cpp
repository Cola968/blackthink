// Source-only prototype tests. Independent per-square geometry; no engine training.
#include "kz_lite.hpp"
#include "movegen.hpp"
#include <cstdlib>
#include <algorithm>
#include <cstdio>
using namespace bt;
using namespace bt::research;
static void check(bool x,const char* m){ if(!x){std::fprintf(stderr,"FAIL %s\n",m);std::exit(1);} }
static KzCounts oracle(const Position& p) {
  KzCounts r{};
  for(int c=0;c<2;++c) {
    const int k=p.king_sq(Color(c));
    for(int q=0;q<64;++q) {
      if((p.occupied() & att::bit(q)) || std::max(std::abs(q%8-k%8),std::abs(q/8-k/8))!=1) continue;
      bool ap=false,an=false;
      for(int s=0;s<64;++s) {
        const int dx=std::abs(q%8-s%8),dy=q/8-s/8;
        if(p.pieces(Color(c^1),PAWN)&att::bit(s)) ap |= dx==1 && dy==(c==0?-1:1);
        if(p.pieces(Color(c^1),KNIGHT)&att::bit(s)) an |= dx*std::abs(dy)==2;
      }
      r.pawn[c]+=ap; r.knight[c]+=an;
    }
  }
  return r;
}
static void verify(const Position& p) {
  auto a=kz_counts(p), b=oracle(p);
  for(int c=0;c<2;++c) check(a.pawn[c]==b.pawn[c]&&a.knight[c]==b.knight[c],"geometry");
  auto ids=kz_ids(a,p.side);
  for(int j=0;j<4;++j) check(ids[j]>=j*9&&ids[j]<(j+1)*9,"range");
}
static void test(const char* fen,const char* move=nullptr) {
  Position p; check(p.set_fen(fen),"FEN"); verify(p);
  auto a=kz_ids(kz_counts(p),p.side);
  Undo u; p.make_null(u); verify(p);
  auto b=kz_ids(kz_counts(p),p.side);
  check(a[0]==b[2]-18 && a[1]==b[3]-18 && a[2]==b[0]+18 && a[3]==b[1]+18,"null role swap");
  p.unmake_null(u); verify(p); check(a==kz_ids(kz_counts(p),p.side),"undo null");
  if(move) {
    Move m=parse_uci_move(p,move); check(m.v!=0,"legal move");
    p.make(m,u); verify(p); p.unmake(m,u); verify(p);
    check(a==kz_ids(kz_counts(p),p.side),"undo move");
  }
}
int main() {
  test(Position::START_FEN,"e2e4");
  test("k7/8/8/8/8/3p1n2/8/4K3 w - - 0 1");
  test("7k/8/8/8/8/1n6/p7/3K4 b - - 0 1");
  test("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1","e1g1");
  test("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1","e5d6");
  test("4k3/P7/8/8/8/8/8/4K3 w - - 0 1","a7a8n");
  std::puts("KZ synthetic tests passed"); return 0;
}
