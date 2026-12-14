#include "check_filter.hpp"
#include "movegen.hpp"
#include <iostream>
using namespace bt;
int main() {
  Position p; std::string fen; unsigned long long positions=0, moves=0, rejected=0, checks=0, special=0;
  while (std::getline(std::cin,fen)) {
    if (!p.set_fen(fen)) return 3;
    if (p.attacked(p.king_sq(~p.side), p.side)) return 4;
    ++positions; MoveList l; generate_legal(p,l);
    for(Move m:l) {
      bool possible=may_give_check(p,m);
      Undo u; p.make(m,u); bool actual=p.in_check(); p.unmake(m,u);
      ++moves; rejected+=!possible; checks+=actual;
      special+=m.is_promo() || m.flags()==EP_CAPTURE || m.flags()==KING_CASTLE || m.flags()==QUEEN_CASTLE;
      if (actual && !possible) { std::cerr<<fen<<" "<<m.str()<<"\n"; return 1; }
    }
  }
  std::cout<<positions<<" positions "<<moves<<" moves "<<checks<<" checks "<<special<<" special "<<rejected<<" safely filtered\n";
}
