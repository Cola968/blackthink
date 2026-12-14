#include "position.hpp"
#include "movegen.hpp"
#include "see.hpp"
#include <iostream>
using namespace bt;
int main(){
 Position p; p.set_fen("4k3/8/8/8/8/8/pR6/1r2K3 w - - 0 1");
 Move m=parse_uci_move(p,"b2b1");std::cout << "promotion recapture: " << p.fen() << " Rxb1 SEE=" << see_value(p,m) << "\n";
 Undo u;p.make(m,u);Move reply=parse_uci_move(p,"a2b1q");std::cout << "axb1=Q+ legal=" << (reply!=Move()) << "\n";p.make(reply,u);MoveList a;generate_legal(p,a);int caps=0;for(int i=0;i<a.n;i++)caps+=a.m[i].is_capture();std::cout<<"after recapture legal captures=" << caps << "; material loss=-850 cp (950 queen - 100 pawn, equal rooks exchanged)\n";
 p.set_fen("b7/k2B4/8/8/2K5/8/8/8 w - - 0 1");std::cout << "same-color bishops: " << p.fen() << " insufficient_material=" << p.insufficient_material() << "\n";
}
