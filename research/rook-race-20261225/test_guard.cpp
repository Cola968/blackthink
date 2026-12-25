#include "rook_race.hpp"
#include <cassert>
#include <iostream>
using namespace bt;
int main(){
 Position p;
 for(const char* x:{"8/8/1k4P1/1p6/8/R7/p5K1/r7 w - - 2 51","R7/P5k1/r7/8/1P6/1K4p1/8/8 b - - 2 51"}){
   assert(p.set_fen(x));assert(detail::rook_race_horizon(p));
   p.halfmove=98;assert(!detail::rook_race_horizon(p));
   p.halfmove=2;p.castling=WK;assert(!detail::rook_race_horizon(p));
   p.castling=0;p.ep=24;assert(!detail::rook_race_horizon(p));
 }
 assert(p.set_fen("R7/P5k1/r7/8/1P6/1K4p1/8/8 b - - 2 51"));
 assert(detail::rook_race_horizon(p));
 assert(p.set_fen("8/8/1k4P1/1p6/8/R7/p5K1/3r4 w - - 2 51"));assert(!detail::rook_race_horizon(p));
 assert(p.set_fen("8/6r1/1k4P1/1p6/8/R7/p5K1/8 w - - 2 51"));assert(!detail::rook_race_horizon(p)); // own promotion lane blocked
 assert(p.set_fen(Position::START_FEN));assert(!detail::rook_race_horizon(p));
 assert(p.set_fen("8/8/1k4P1/1p6/8/R7/p5K1/r5n1 w - - 2 51"));assert(!detail::rook_race_horizon(p));
 std::cout<<"rook race true for both color-reflections, false for unblocked defending pawn, blocked attacking lane, extra minor, EP/castling/rule50 and startpos\n";
}
