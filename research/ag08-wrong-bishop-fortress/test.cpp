#include "position.hpp"
#include "fortress.hpp"
#include <fstream>
#include <iostream>
#include <string>
int main(int argc, char** argv) {
  if(argc!=2) return 2;
  std::ifstream in(argv[1]);
  std::string line; int count=0,pos=0,neg=0;
  while(std::getline(in,line)) {
    const bool expected=line[0]=='1';
    bt::Position p;
    if(!p.set_fen(line.substr(2))) { std::cerr<<"invalid fixture "<<line<<'\n'; return 3; }
    if(bt::research::wrong_bishop_rook_pawn_draw(p,false)) {std::cerr<<"default-off mismatch "<<line<<'\n';return 4;}
    if(bt::research::wrong_bishop_rook_pawn_draw(p,true)!=expected) {std::cerr<<"predicate mismatch "<<line<<'\n';return 5;}
    if(expected && p.insufficient_material()) {std::cerr<<"not a distinct case "<<line<<'\n';return 6;}
    ++count; if(expected) ++pos;else ++neg;
  }
  if(!in.eof() || count<256 || !pos || !neg) return 7;
  // Conservative raw-state guards, including malformed FEN flags accepted by
  // the reference parser; genuine legal search supplies valid positions.
  bt::Position p;
  if(!p.set_fen("7k/8/8/8/7P/8/8/KB6 b - h3 0 1") ||
    bt::research::wrong_bishop_rook_pawn_draw(p,true)) return 8;
  if(!p.set_fen("7k/8/8/8/7P/8/8/KB6 b K - 0 1") ||
    bt::research::wrong_bishop_rook_pawn_draw(p,true)) return 9;
  for(int hm : {99,100}) {
    if(!p.set_fen("7k/8/8/8/7P/8/8/KB6 b - - "+std::to_string(hm)+" 1") ||
      !bt::research::wrong_bishop_rook_pawn_draw(p,true)) return 10;
  }
  if(p.set_fen("7k/6K1/8/8/7P/8/8/1B6 w - - 0 1")) return 11;
  std::cout<<"PASS predicate ON/OFF parity "<<count<<", novel draw-positive="<<pos<<", negatives="<<neg<<'\n';
}
