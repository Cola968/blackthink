#include "search.hpp"
#include <iostream>
#include <cstdlib>
using namespace bt;
void ck(bool b,const char* s){if(!b){std::cerr<<"FAIL "<<s<<"\n";std::exit(1);}}
SearchResult probe(Search& s,const char* fen,const char* move,int mode){
 Position p;ck(p.set_fen(fen),"FEN");auto m=parse_uci_move(p,move);ck(!(m==Move()),"legal root");
 s.params.ClaimDraw=mode; s.apply_params(); Limits l;l.depth=2;l.searchmoves={m};
 auto r=s.run(p,{},l);ck(r.best==m && r.depth>0 && r.nodes>0,"real completed root");
 std::cout<<mode<<" "<<move<<" score "<<r.score<<" nodes "<<r.nodes<<" depth "<<r.depth<<"\n";return r;
}
int main(){
 Search s(1);
 const char* no_zero="7k/8/8/8/8/8/R7/K7 b - - 99 1";
 ck(probe(s,no_zero,"h8g8",1).score==0,"winning rook cannot avoid opponent next claim without zeroing");
 const char* losing="7k/8/8/8/8/8/R3P3/K7 b - - 99 1";
 auto legacy=probe(s,losing,"h8g8",0),optional=probe(s,losing,"h8g8",1);
 ck(legacy.score==0 && optional.score<0,"winning opponent may decline 50 claim; no false automatic draw");
 ck(probe(s,losing,"h8g8",2).score==0,"server actual reached50 draw");
 const char* winning="7k/8/8/8/8/8/R7/K7 w - - 99 1";
 ck(probe(s,winning,"a2a3",1).score==0,"losing opponent legal claim option");
 ck(probe(s,"7k/8/8/8/8/8/R7/K7 b - - 149 1","h8g8",1).score==0,"75 automatic child");
 ck(probe(s,"7k/5Q2/6K1/8/8/8/8/8 w - - 149 1","f7g7",1).score>=VALUE_MATE_BOUND,"mate at 150 wins");
 ck(probe(s,"7k/5Q2/6K1/8/8/8/8/8 w - - 99 1","f7g7",2).score>=VALUE_MATE_BOUND,"server mate at 100 wins");
 std::cout<<"G3 optional draw actual search fixtures PASS\n";
}
