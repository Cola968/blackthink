#include "position.hpp"
#include "movegen.hpp"
#include "see.hpp"
#include <iostream>
using namespace bt;
int main(){
 for(const char* fen:{"6B1/7p/4nkpP/8/2p3K1/P7/1P6/8 b - - 7 52","2kqb2r/5p2/1n1p1Np1/2pBb1Qp/p1P1P3/P3N2P/5PP1/1R4K1 w - - 18 42","8/3B3p/6pP/4k1K1/2p2n2/P7/1P6/8 b - - 3 50"}){
  Position p;p.set_fen(fen);Undo u;p.make_null(u);MoveList list;generate_legal_tactical(p,list);
  std::cout<<fen<<"\n";
  for(Move m:list){std::cout<<m.str()<<" see "<<see_value(p,m)<<"\n";}
 }
}
