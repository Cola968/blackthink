#include "evaluator.hpp"
#include "movegen.hpp"
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>
using namespace bt;
int main(int argc,char**argv){
  if(argc!=3)return 2;
  std::string err;
  auto orig=nnue::load_file(argv[1],err);
  if(!orig){std::cerr<<err;return 3;}
  auto wide=nnue::load_file(argv[2],err);
  if(!wide){std::cerr<<err;return 3;}
  if(orig->hidden>=wide->hidden||orig->arch!=wide->arch||orig->bucket_scheme!=wide->bucket_scheme)return 4;
  Evaluator a,b;
  a.set_network(orig);b.set_network(wide);
  std::mt19937 rng(1206);
  int positions=0, checks=0, castles=0, eps=0, promos=0;
  auto check=[&](Position& p){
    nnue::set_simd_enabled(false);
    int s=a.evaluate(p),w=b.evaluate(p);
    nnue::set_simd_enabled(true);
    int av=a.evaluate(p),bv=b.evaluate(p);
    if(s!=w||s!=av||s!=bv||!a.top_matches_refresh(p)||!b.top_matches_refresh(p)){
      std::cerr<<"Mismatch "<<p.fen()<<" "<<s<<" "<<w<<" "<<av<<" "<<bv<<"\n";
      throw std::runtime_error("widen parity");
    }
    ++checks;
  };
  try{
    std::string fen;
    while(std::getline(std::cin,fen)){
      if(fen.empty())continue;
      Position p;
      if(!p.set_fen(fen))throw std::runtime_error("invalid fixture: "+fen);
      ++positions;a.reset(p);b.reset(p);check(p);
      std::vector<std::pair<Move,Undo>> history;
      for(int i=0;i<16;++i){
        MoveList l;generate_legal(p,l);
        if(!l.n)break;
        Move m=l.m[rng()%l.n];
        castles+=m.flags()==KING_CASTLE||m.flags()==QUEEN_CASTLE;
        eps+=m.flags()==EP_CAPTURE;promos+=m.is_promo();
        Undo u;a.push(p,m);b.push(p,m);p.make(m,u);history.emplace_back(m,u);check(p);
      }
      while(!history.empty()){
        auto [m,u]=history.back();history.pop_back();p.unmake(m,u);a.pop();b.pop();check(p);
      }
    }
    std::cout<<"positions="<<positions<<" checks="<<checks<<" avx2="<<nnue::avx2_supported()
             <<" castle="<<castles<<" ep="<<eps<<" promo="<<promos<<"\n";
    return positions?0:5;
  }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
