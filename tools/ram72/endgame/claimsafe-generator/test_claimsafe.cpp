#include "src/claimsafe.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
using namespace bt;
#define REQ(x) do{if(!(x)){std::fprintf(stderr,"FAIL line%d %s\n",__LINE__,#x);std::exit(1);}}while(0)
using namespace claimsafe;
static void play(Position& p,History& h,const char* u){Move m=parse_uci_move(p,u);REQ(m!=Move());Undo x;p.make(m,x);h.observe(p);}
static void fixture(const char* fen,const char* terminal_reason,bool fifty_current,bool fifty_by) {
 Position p;REQ(p.set_fen(fen));History h;h.observe(p);MoveList l;l.n=0;generate_legal(p,l);
 auto t=terminal(p,l,h);if(terminal_reason)REQ(t.reason&&std::strcmp(t.reason,terminal_reason)==0);else REQ(!t.reason);
 auto c=claims(p,l,h);REQ(c.fifty_current==fifty_current);REQ((c.fifty_move!=Move())==fifty_by);
 if(terminal_reason)REQ(!c.any());
}
int main(){
 Position p;History h;h.observe(p);MoveList l;l.n=0;generate_legal(p,l);REQ(!claims(p,l,h).any());
 for(int i=0;i<2;++i){play(p,h,"g1f3");play(p,h,"g8f6");play(p,h,"f3g1");
   l.n=0;generate_legal(p,l);auto c=claims(p,l,h);if(i==1){std::printf("probe %s %d %d %s\n",p.fen().c_str(),h.count(p,l),c.three_current,c.three_move.str().c_str());REQ(!c.three_current&&c.three_move.str()=="f6g8");}else REQ(!c.any());
   play(p,h,"f6g8");
 }
 l.n=0;generate_legal(p,l);REQ(claims(p,l,h).three_current);REQ(!terminal(p,l,h).reason);
 for(int i=0;i<2;++i){play(p,h,"g1f3");play(p,h,"g8f6");play(p,h,"f3g1");play(p,h,"f6g8");}
 l.n=0;generate_legal(p,l);REQ(std::strcmp(terminal(p,l,h).reason,"fivefold")==0&&!claims(p,l,h).any());
 fixture("8/8/8/8/8/8/4k3/R5K1 w - - 99 50",nullptr,false,true);
 fixture("8/8/8/8/8/8/4k3/R5K1 w - - 100 50",nullptr,true,false);
 fixture("8/8/8/8/8/8/4k3/R5K1 w - - 150 76","seventyfive",false,false);
 fixture("7k/6Q1/6K1/8/8/8/8/8 b - - 150 76","mate",false,false);
 fixture("7k/5Q2/6K1/8/8/8/8/8 b - - 150 76","stalemate",false,false);
 fixture("8/8/8/8/8/8/4k3/6K1 w - - 100 50","dead-material",false,false);
 fixture("7k/8/8/8/8/4b3/8/K1B5 w - - 100 50","dead-material",false,false);
 Position q,r;MoveList ql,rl;
 REQ(q.set_fen("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1"));REQ(r.set_fen("4k3/8/8/3pP3/8/8/8/4K3 w - - 0 1"));ql.n=0;generate_legal(q,ql);rl.n=0;generate_legal(r,rl);REQ(exact_key(q,ql)!=exact_key(r,rl));
 REQ(q.set_fen("k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 1"));REQ(r.set_fen("k3r3/8/8/3pP3/8/8/8/4K3 w - - 0 1"));ql.n=0;generate_legal(q,ql);rl.n=0;generate_legal(r,rl);REQ(exact_key(q,ql)==exact_key(r,rl));
 REQ(q.set_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 99 50"));ql.n=0;generate_legal(q,ql);History castle;castle.observe(q);auto initial=exact_key(q,ql);REQ(claims(q,ql,castle).fifty_move!=Move());play(q,castle,"e1g1");REQ(q.halfmove==100);ql.n=0;generate_legal(q,ql);REQ(exact_key(q,ql)!=initial);
 bool both[2]={true,true},white_only[2]={true,false},black_only[2]={false,true};REQ(hold_decisive(0,white_only));REQ(!hold_decisive(2,white_only));REQ(hold_decisive(2,black_only));REQ(!hold_decisive(1,both));REQ(!hold_decisive(-1,both));
 std::puts("PASS native claim helper: current/prospective, fivefold/75, terminal precedence, EP identities, castling, whole-game hold");
}
