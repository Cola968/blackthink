#include "draw_claim.hpp"
#include "tt.hpp"
#include <iostream>
#include <cstdlib>
using namespace bt;
void ck(bool b,const char* s){if(!b){std::cerr<<"FAIL "<<s<<"\n";std::exit(1);}}
void play(Position& p,std::vector<U64>& h,const char* m){Move x=parse_uci_move(p,m);ck(!(x==Move()),m);Undo u;p.make(x,u);h.push_back(p.key());}
int main(){
 Position p;std::vector<U64> h{p.key()};claim::History rolling;rolling.reset(p,h);
 auto equal=[&](){auto e=claim::recompute(p,h),a=rolling.current();ck(a.digest==e.digest&&a.count==e.count&&a.reps==e.reps&&a.repeated[0]==e.repeated[0]&&a.repeated[1]==e.repeated[1],"rolling exact recompute");ck(rolling.key(p,false,0)==claim::tt_key(p,h,false,0),"rolling key");};equal();
 const char* loop[]={"g1f3","g8f6","f3g1","f6g8"};
 for(int j=0;j<4;++j){
   for(int i=0;i<4;++i){
     if(j==1 && i==3) {auto a=claim::status(p,h);ck(a.available&&!a.automatic,"intended legal third");ck(!claim::status(p,h,parse_uci_move(p,"f6g8")).available,"excluded intended move");}
     play(p,h,loop[i]);rolling.push(p,h);equal();
   }
   auto a=claim::status(p,h);
   ck(a.automatic==(j==3),"fivefold only");
   if(j==0)ck(!a.available,"twofold is not claim");
   ck(claim::status(p,h,Move(),2).automatic==(j>=1),"server reached third only");
   if(j==1||j==2)ck(a.available,"three/fourfold optional");
 }
 // Irreversible reset and null reset; make/unmake restores exact prior context.
 { auto before=rolling.key(p,false,0); Position saved=p;Undo u;auto m=parse_uci_move(p,"e2e4");p.make(m,u);h.push_back(p.key());rolling.push(p,h);equal();rolling.pop();h.pop_back();p.unmake(m,u);equal();ck(p.key()==saved.key()&&rolling.key(p,false,0)==before,"zeroing restore");
 p.make_null(u);h.push_back(p.key());rolling.push(p,h);equal();ck(rolling.key(p,false,1)==claim::tt_key(p,h,false,1),"null exact");rolling.pop();h.pop_back();p.unmake_null(u);equal();ck(rolling.key(p,false,0)==before,"null restore"); }
 Position q;ck(q.set_fen("7k/8/8/8/8/8/R7/K7 w - - 99 1"),"halfmove99");std::vector<U64> qh{q.key()};
 ck(claim::status(q,qh).available,"intended quiet50");ck(!claim::status(q,qh,Move(),2).automatic,"server not prospective auto");
 ck(q.set_fen("8/8/8/8/8/1b6/2k4P/K7 w - - 99 1"),"only zeroing moves FEN");qh={q.key()};ck(!claim::status(q,qh).available,"no quiet legal intended claim");
 ck(q.set_fen("7k/8/8/8/8/8/R7/K7 w - - 100 1"),"hm100");qh={q.key()};
 ck(claim::status(q,qh).available&&!claim::status(q,qh).automatic,"50 optional");ck(claim::status(q,qh,Move(),2).automatic,"server reached50");
 ck(q.set_fen("7k/8/8/8/8/8/R7/K7 w - - 149 1"),"hm149");qh={q.key()};
 ck(claim::status(q,qh).available&&!claim::status(q,qh).automatic,"149 optional");
 ck(q.set_fen("7k/8/8/8/8/8/R7/K7 w - - 150 1"),"hm150");qh={q.key()};
 ck(claim::status(q,qh).automatic,"75 automatic");
 ck(q.set_fen("7k/6Q1/6K1/8/8/8/8/8 b - - 150 1"),"mate FEN");qh={q.key()};
 ck(claim::status(q,qh).mate&&!claim::status(q,qh).automatic,"mate precedes 75");ck(claim::status(q,qh,Move(),2).mate&&!claim::status(q,qh,Move(),2).automatic,"server mate precedence");
 Position a,b;
 ck(a.set_fen("4r2k/8/8/3pP3/8/8/8/4K3 w - d6 0 1"),"pinned EP");ck(b.set_fen("4r2k/8/8/3pP3/8/8/8/4K3 w - - 0 1"),"no EP");
 ck(a.key()==b.key(),"illegal EP not repetition identity");
 ck(a.set_fen("7k/8/8/3pP3/8/8/8/4K3 w - d6 0 1"),"legal EP");ck(b.set_fen("7k/8/8/3pP3/8/8/8/4K3 w - - 0 1"),"no EP2");
 ck(a.key()!=b.key(),"legal EP identity");
 ck(a.set_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"),"castle");ck(b.set_fen("r3k2r/8/8/8/8/8/8/R3K2R w - - 0 1"),"no castle");ck(a.key()!=b.key(),"castling identity");
 // Same board and exact halfmove but a known repeated vs truncated history cannot share score.
 TranspositionTable tt(1);auto k1=claim::tt_key(p,h,false,0), k2=claim::tt_key(p,{p.key()},false,0);
 ck(k1!=claim::tt_key(p,h,false,0,2),"policy domain");
 ck(k1!=k2 && k1!=claim::tt_key(p,h,true,0) && k1!=claim::tt_key(p,h,false,1),"history/root/null domain");
 tt.store(k1,std::uint8_t(p.halfmove),Move(),0,0,3,BOUND_EXACT,false);TTEntry e;
 ck(tt.probe(k1,std::uint8_t(p.halfmove),e)&&e.score==0,"same history exact");
 ck(!tt.probe(k2,std::uint8_t(p.halfmove),e),"no history claim TT leak");
 std::cout<<"G3 draw claim rule and TT context fixtures PASS\n";
}
