// Offline feature probe. No change to production evaluation or search.
#include "position.hpp"
#include "movegen.hpp"
#include "nnue.hpp"
#include "evaluator.hpp"
#include <array>
#include <iostream>
#include <sstream>
#include <string>
#include <cstdlib>
using namespace bt;
struct Threat {
  std::array<int,5> attacked{}, hanging{};
  int king_ring=0, pinned_attacked=0;
  bool operator==(const Threat&) const = default;
};
static Threat extract(const Position& p, Color c) {
  Threat f;
  auto pinned=p.absolute_pins(c);
  for(int t=0;t<5;++t){
    U64 b=p.pieces(c, PieceType(t));
    while(b){int s=__builtin_ctzll(b); b&=b-1;
      if(p.attacked(s,~c)){++f.attacked[t]; if(!p.attacked(s,c))++f.hanging[t]; if(pinned&(1ULL<<s))++f.pinned_attacked;}
    }
  }
  int k=p.king_sq(c);if(k<0||k>=64) return f;
  for(int dr=-1;dr<=1;++dr)for(int df=-1;df<=1;++df){
    int r=k/8+dr, file=k%8+df; if(r<0||r>=8||file<0||file>=8)continue;
    if(p.attacked(r*8+file,~c))++f.king_ring;
  }
  return f;
}
static void header() {
  std::cout << "case,move,static_cp";
  for (const char* side : {"us", "them"}) {
    for (const char* kind : {"attacked", "hanging"})
      for (const char* piece : {"p", "n", "b", "r", "q"})
        std::cout << ',' << side << '_' << kind << '_' << piece;
    std::cout << ',' << side << "_king_ring," << side << "_pinned_attacked";
  }
  std::cout << '\n';
}
static void print(const Threat& f){for(int x:f.attacked)std::cout<<','<<x;for(int x:f.hanging)std::cout<<','<<x;std::cout<<','<<f.king_ring<<','<<f.pinned_attacked;}
int main(int argc,char**argv){
  if(argc==2 && std::string(argv[1])=="--selftest"){
    Position a,b,c;
    if(!a.set_fen("k3r3/8/8/8/8/4Q3/8/6K1 w - - 0 1")||!b.set_fen("k3r3/8/8/8/8/4Q3/3B4/6K1 w - - 0 1")||!c.set_fen("6k1/8/4q3/8/8/8/8/K3R3 b - - 0 1"))return 6;
    auto fa=extract(a,WHITE),fb=extract(b,WHITE),fc=extract(c,BLACK);
    if(fa.attacked[QUEEN]!=1||fa.hanging[QUEEN]!=1||fb.attacked[QUEEN]!=1||fb.hanging[QUEEN]!=0||!(fa==fc))return 7;
    std::cout<<"PASS attacked/defended and color-rank reflection\n";return 0;
  }
  bool root_mode=argc==3 && std::string(argv[2])=="--root";
  if(argc!=2&&!root_mode)return 2;std::string err; auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
  Evaluator ev;ev.set_network(net); header();
  std::string line;while(std::getline(std::cin,line)){
    std::istringstream ss(line);int id;if(!(ss>>id))return 8;std::string fen;std::getline(ss,fen);if(!fen.empty())fen.erase(0,1);
    Position p;if(!p.set_fen(fen))return 4;Color root=p.side;ev.reset(p);
    if(root_mode){std::cout<<id<<",root,"<<ev.evaluate(p);print(extract(p,root));print(extract(p,~root));std::cout<<'\n';continue;}
    MoveList moves;generate_legal(p,moves);auto key=p.key();auto original=p.fen();
    for(auto m:moves){Undo u;ev.push(p,m);p.make(m,u);int v=-ev.evaluate(p);std::cout<<id<<','<<m.str()<<','<<v; print(extract(p,root));print(extract(p,~root));std::cout<<'\n';p.unmake(m,u);ev.pop();if(p.key()!=key||p.fen()!=original)return 5;}
  }
}
