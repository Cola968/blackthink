#include "search.hpp"
#include <iostream>
using namespace bt;
int main(int argc, char** argv) {
  if(argc!=2) return 2;
  std::string err;
  auto net=nnue::load_file(argv[1],err);
  if(!net || net->hidden!=256) return 2;
  const char* fens[]={Position::START_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
    "7k/P4K2/6B1/8/8/2b5/8/8 w - - 0 1"};
  for(int mode=0;mode<=2;++mode) {
    for(int i=0;i<4;++i) {
      Position p;
      if(!p.set_fen(fens[i])) return 2;
      Search s; s.params.post_lmr=mode; s.ev_.set_network(net);
      Limits l;l.depth=i<2?11:8;
      auto r=s.run(p,{},l);
      MoveList moves;generate_legal(p,moves);
      bool legal=false;for(int j=0;j<moves.n;++j) legal |= moves.m[j]==r.best;
      if(!legal || (i>=2 && r.score!=VALUE_MATE-1)) return 1;
      std::cout<<mode<<" "<<i<<" "<<r.best.str()<<" "<<r.score<<" "<<r.nodes<<"\n";
    }
  }
}
