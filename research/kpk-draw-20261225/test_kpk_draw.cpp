#include "kpk_draw.hpp"
#include <fstream>
#include <vector>
#include <iostream>
#include <array>
#include <cassert>
std::string fen(int s,int w,int b,int p,bool flip,int hm=0,std::string ep="-",std::string castle="-"){
 std::array<char,64> board{}; const int x=flip?56:0;
 board[w^x]=flip?'k':'K'; board[b^x]=flip?'K':'k'; board[p^x]=flip?'p':'P';
 std::string f;
 for(int r=7;r>=0;--r){int empty=0;for(int a=0;a<8;++a){char c=board[r*8+a];if(!c){++empty;continue;}if(empty){f+=char('0'+empty);empty=0;}f+=c;}if(empty)f+=char('0'+empty);if(r)f+='/';}
 f+=((s!=flip)?" b ":" w ")+castle+" "+ep+" "+std::to_string(hm)+" 1";return f;
}
int main(){
 std::ifstream f("table.bin",std::ios::binary);
 std::vector<unsigned char> t(std::istreambuf_iterator<char>(f),{});
 assert(t.size()==393216);
 bt::Position p;
 unsigned valid=0,draws=0,wins=0,invalid=0;
 for(unsigned i=0;i<t.size();++i){
  int x=i, ps=x%48+8;x/=48;int b=x%64;x/=64;int w=x%64,side=x/64;
  if(t[i]==2){++invalid;continue;}
  for(bool fl:{false,true}){
   assert(p.set_fen(fen(side,w,b,ps,fl)));
   bool z=bt::detail::kpk_theoretical_draw(p);
   assert(z==(t[i]==0));++valid;draws+=z;wins+=!z;
   assert(p.set_fen(fen(side,w,b,ps,fl,99)));
   assert(bt::detail::kpk_theoretical_draw(p)==z);
   p.ep=ps;assert(!bt::detail::kpk_theoretical_draw(p));p.ep=bt::NO_SQ;
   p.castling=bt::WK;assert(!bt::detail::kpk_theoretical_draw(p));
  }
 }
 assert(draws==217576 && wins==445128 && invalid==61864);
 for(auto f:{bt::Position::START_FEN,"8/8/8/8/8/1k6/2K5/8 w - - 0 1","8/8/8/8/2P5/1k6/2K5/3p4 w - - 0 1","8/8/8/8/2R5/1k6/2K5/8 w - - 0 1"}) {
  if(p.set_fen(f))assert(!bt::detail::kpk_theoretical_draw(p));
 }
 std::cout<<"valid mirrored states "<<valid<<", draws "<<draws<<", wins rejected "<<wins<<", invalid states excluded "<<invalid<<"; halfmove99, castling, EP guards pass\n";
}
