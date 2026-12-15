#include "movegen.hpp"
#include "see.hpp"
#include <iostream>
using namespace bt;
int main() {
 struct Case { const char* fen; const char* uci; };
 for (Case c : {
    Case{"r6k/3rQ1pp/8/8/8/pBnq2P1/2R2P1P/4R1K1 w - - 0 48", "e7e8"},
    Case{"3k2r1/2q2bNN/3p1pPQ/2pP3p/p1Pb4/P6P/6P1/2R4K b - - 0 46", "f7g6"},
    Case{"2k4r/2q2b1N/3pNppQ/2pP3p/p1Pb1P2/P6P/6P1/4R2K b - - 7 46", "f7e6"},
    Case{"2k4r/2q2b1N/3pNppQ/2pP3p/p1Pb1P2/P6P/6PK/4R3 b - - 7 46", "f7e6"}
 }) {
    Position p; if(!p.set_fen(c.fen))return 1; Move m=parse_uci_move(p,c.uci); if(m==Move())return 2;
    std::cout<<c.fen<<" move "<<m.str()<<" see "<<see_value(p,m)<<"\n";
    Position pass=p; Undo nu; pass.make_null(nu);
    MoveList threats; generate_legal(pass, threats);
    std::cout<<"after pass enemy mate-in-one:";
    for(Move t:threats){Undo ut;pass.make(t,ut);if(pass.in_check()&&!has_legal_move(pass,1))std::cout<<" "<<t.str();pass.unmake(t,ut);}
    std::cout<<"\n";
    Undo u; p.make(m,u); MoveList replies; generate_legal(p,replies);
    std::cout<<"gives_check "<<p.in_check()<<" replies "<<replies.n<<"\n";
    for(Move r:replies) {
       int see=see_value(p,r);
       Undo ur; p.make(r,ur); MoveList moves; generate_legal(p,moves);
       std::cout<<"reply "<<r.str()<<" see "<<see<<" mate-in-one:";
       for(Move t:moves){Undo ut;p.make(t,ut);if(p.in_check()&&!has_legal_move(p))std::cout<<" "<<t.str();p.unmake(t,ut);}
       std::cout<<"\n";p.unmake(r,ur);
    }
 }
}
