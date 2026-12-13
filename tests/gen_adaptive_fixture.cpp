// Synthetic technical fixtures only; never use as training or Elo evidence.
#include "search.hpp"
#include <iostream>
#include <random>
#include <memory>
#include <set>
int main(int argc,char**argv){
  if(argc!=2)return 2;
  std::string err; auto net=bt::nnue::load_file(argv[1],err);
  if(!net)return 3;
  auto s=std::make_unique<bt::Search>(16);s->ev_.set_network(net);
  std::mt19937 rng(34782); std::set<std::string> seen;
  bt::Limits lim;lim.nodes=4000;
  int id=0;
  for(int game=0;game<40;++game){
    bt::Position p;s->clear();
    std::vector<bt::U64> hist;
    for(int ply=0;ply<70;++ply){
      bt::MoveList moves;bt::generate_legal(p,moves);
      if(!moves.n||p.halfmove>=90||p.insufficient_material())break;
      if(ply>=10 && ply%3==1 && seen.insert(p.fen()).second)
        std::cout<<id++<<"\t"<<(id%4==0?"hard":"easy")<<"\t"<<p.fen()<<"\n";
      bt::Move m=moves.m[rng()%moves.n];
      if(ply>=8){
        s->stop=false;
        auto r=s->run(p,hist,lim);
        if(!r.depth)break;
        m=r.best;
      }
      hist.push_back(p.key());bt::Undo u;p.make(m,u);
    }
  }
}
