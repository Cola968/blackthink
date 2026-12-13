#include "evaluator.hpp"
#include "movegen.hpp"
#include <iostream>
#include <random>
#include <stdexcept>
#include <vector>
using namespace bt;
struct Step { Move m; Undo u; bool null; };
int main(int argc,char**argv){
  if(argc!=2)return 2;
  std::string err;
  auto net=nnue::load_file(argv[1],err);
  if(!net){std::cerr<<err;return 3;}
  Evaluator ev;ev.set_network(net);
  std::mt19937 gen(78123);
  std::uint64_t checks=0, deferred=0, nulls=0, castles=0, eps=0, promos=0, skips=0;
  auto verify=[&](Position& p) {
    if(!ev.top_matches_refresh(p))throw std::runtime_error("accumulator mismatch: "+p.fen());
    const int stm=p.side;
    const auto* a=ev.top_acc(stm);const auto* b=ev.top_acc(stm^1);
    auto s=nnue::evaluate_scalar(*net,a,b,nnue::output_bucket(p,net->bucket_scheme));
    if(ev.evaluate(p)!=s)throw std::runtime_error("score mismatch: "+p.fen());
    ++checks;
  };
  std::string fen;
  while(std::getline(std::cin,fen)){
    if(fen.empty())continue;
    Position p;if(!p.set_fen(fen))throw std::runtime_error("invalid fen "+fen);
    ev.reset(p);
    for(int branch=0;branch<3;++branch){
      std::vector<Step> path;
      // Build multiple unevaluated frames with occasional nulls; reuse
      // the same stack slots on the next branch, including king transitions.
      for(int i=0;i<24;++i){
        MoveList l;generate_legal(p,l);
        if(!l.n)break;
        const bool do_null=!p.in_check() && i%5==1;
        if(do_null){
          Undo u;ev.push_null();p.make_null(u);path.push_back({{},u,true});++nulls;
        }else{
          Move m=l.m[gen()%l.n];
          if(branch==0)for(auto x:l)if(x.is_promo() || x.flags()==KING_CASTLE || x.flags()==QUEEN_CASTLE || x.flags()==EP_CAPTURE){m=x;break;}
          castles+=m.flags()==KING_CASTLE||m.flags()==QUEEN_CASTLE;
          eps+=m.flags()==EP_CAPTURE;promos+=m.is_promo();
          Undo u;ev.push(p,m);p.make(m,u);path.push_back({m,u,false});
        }
        if(i%7==6){verify(p);++deferred;}else ++skips;
      }
      verify(p);
      while(!path.empty()){
        auto s=path.back();path.pop_back();
        if(s.null)p.unmake_null(s.u);else p.unmake(s.m,s.u);
        ev.pop();
        if(path.size()%3==0)verify(p);
      }
      if(ev.depth()!=0)throw std::runtime_error("ply mismatch");
      verify(p);
    }
  }
  std::cout<<"checks="<<checks<<" deferred_chains="<<deferred<<" skipped_immediate="<<skips
           <<" null="<<nulls<<" castle="<<castles<<" ep="<<eps<<" promotions="<<promos<<"\n";
  return checks?0:4;
}
