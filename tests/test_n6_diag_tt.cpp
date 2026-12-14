#include <sstream>
#include <iostream>
#include "evaluator.hpp"
#include "movegen.hpp"
#include "tt.hpp"
#define private public
#include "search.hpp"
#undef private
using namespace bt;
int main() {
 auto run=[](bool seed, bool disable){
  Search s(1);
  s.pos_.set_fen(Position::START_FEN);
  s.keys_.push_back(s.pos_.key()); s.ev_.reset(s.pos_);
  s.params.diag_no_ttcut=disable;
  if(seed) s.tt.store(s.pos_.key(),std::uint8_t(s.pos_.halfmove),Move(),1234,0,BOUND_EXACT);
  return s.qsearch(-VALUE_INF,VALUE_INF,0);
 };
 int clean=run(false,true), on=run(true,false), off=run(true,true);
 std::cout<<"No cache: "<<clean<<"\nTT enabled: "<<on<<"\nDiagNoTTCut=1: "<<off<<"\n";
 return (clean!=1234 && on==1234 && off==clean)?0:1;
}
