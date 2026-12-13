#pragma once
#include <algorithm>
#include <string>
#include <string_view>
#include <cstdint>
#include <charconv>
#include <cmath>
#include <iostream>
#include <memory>
#include <sstream>
#include <vector>
#include "search.hpp"
#include "movegen.hpp"
#include "uci.hpp"

namespace bt::soft_pilot {
// Diagnostic, replay-only: one complete legal trajectory per line,
// game_id TAB move move ... . Never used by production selfplay/labeling.
// Fresh and warm policies replay identical trajectories and repetition history.
inline int run(int argc,char** argv){
  if(argc!=6){std::cerr<<"label-soft-pilot NET HASH MODE OPENING_PLIES\n";return 2;}
  const std::string mode=argv[4];
  const bool narrow=mode=="spike-narrow"||mode=="spike-predict";
  const bool predict=mode=="spike-predict";
  const bool spiked=mode=="spike"||narrow;
  if(mode!="fresh40"&&mode!="warm40"&&mode!="warm7"&&mode!="hard7"&&!spiked)return 2;
  auto num=[](std::string_view s,unsigned& n){
    auto r=std::from_chars(s.data(),s.data()+s.size(),n);
    return r.ec==std::errc{}&&r.ptr==s.data()+s.size();
  };
  unsigned hash=0,opening=0;
  if(!num(argv[3],hash)||hash<1||hash>1024||!num(argv[5],opening)||opening>40)return 2;
  std::string err;auto net=nnue::load_file(argv[2],err);
  if(!net){std::cerr<<err<<'\n';return 2;}
  auto search=std::make_unique<Search>(hash);search->ev_.set_network(net);
  std::string line;unsigned previous=0;bool first=true;
  while(std::getline(std::cin,line)){
    std::istringstream in(line);std::string id,tok;unsigned game=0;
    if(!(in>>id)||!num(id,game)||(!first&&game<=previous))return 3;
    first=false;previous=game;Position p;std::vector<U64> hist;search->clear();
    std::vector<Move> moves; // Validate the entire input game before emitting results.
    Position check=p;
    while(in>>tok){
      auto m=parse_uci_move(check,tok);
      if(m==Move()||moves.size()>=512)return 3;
      moves.push_back(m);Undo u;check.make(m,u);
    }
    if(moves.size()<=opening)return 3;
    for(unsigned ply=0;ply<moves.size();++ply){
      if(ply>=opening){
        if(p.halfmove>=100||p.insufficient_material())break;
        unsigned reps=0;const auto span=std::min<std::size_t>(p.halfmove,hist.size());
        for(std::size_t i=hist.size()-span;i<hist.size();++i)if(hist[i]==p.key())++reps;
        if(reps>=2)break;
        if(mode=="fresh40")search->clear();
        search->stop=false;search->pondering=false;
        Limits lim;lim.nodes=mode=="warm7"?14000:mode=="hard7"?7000:spiked?20000:40000;
        MoveList legal;generate_legal(p,legal);
        if(!legal.n)break;
        bool risk=p.in_check()||legal.n<=2||p.halfmove>=64||__builtin_popcountll(p.occupied())<=8;
        if(spiked){
          // Cheap, conservative king-ring pressure signal; not a tactical proof.
          const int k=p.king_sq(p.side);int ring=0;
          for(int df=-1;df<=1;++df)for(int dr=-1;dr<=1;++dr){
            int f=k%8+df,r=k/8+dr;
            if((df||dr)&&f>=0&&f<8&&r>=0&&r<8&&p.attacked(r*8+f,~p.side))++ring;
          }
          risk|=ring>=(narrow?4:3);
        }
        bool extended=false,stopped_soft=false;Move last;int last_score=0,stable=0;
        std::uint64_t prev_nodes=0,prev_delta=0;
        Search::IterationFn observer;
        if(mode=="warm7"||spiked)observer=[&](const SearchResult& r,std::uint64_t nodes,bool fail_low){
          const bool had=last!=Move();
          const bool changed=had&&last!=r.best;
          const int jump=had?std::abs(r.score-last_score):0;
          if(had&&!changed&&jump<=40&&!fail_low)++stable;else stable=0;
          if(spiked&&r.depth>=5&&had){
            if(narrow)risk|=jump>=120||(fail_low&&jump>=60)||(changed&&jump>=80);
            else risk|=jump>=80||fail_low;
          }
          last=r.best;last_score=r.score;
          const auto delta=nodes-prev_nodes;
          // Predict large iteration cost only for a stable, safe position.
          // It is a heuristic, not a bound; a 20k hard cap remains enforced.
          const double growth=prev_delta?std::clamp(double(delta)/double(prev_delta),1.5,4.0):2.5;
          prev_delta=delta;prev_nodes=nodes;
          const bool protect=narrow
            ? risk||r.depth<5||r.best.is_promo()||std::abs(r.score)>=VALUE_MATE_BOUND
            : risk||stable<1||r.depth<6||r.best.is_capture()||r.best.is_promo()||std::abs(r.score)>=VALUE_MATE_BOUND;
          const bool forecast=predict&&!protect&&!extended&&stable>=1&&r.depth>=6&&nodes>=4500
              &&nodes+growth*delta>12500;
          const auto soft_limit=mode=="spike"?6500u:7000u;
          if(nodes<soft_limit&&!forecast)return false;
          if(spiked&&(extended||protect)){
            extended=true;return false;
          }
          stopped_soft=true;return true;
        };
        auto r=search->run(p,hist,lim,{},false,observer);
        bool ok=false;for(auto m:legal)if(m==r.best)ok=true;
        if(!ok||r.depth<1)return 4;
        std::cout<<game<<'\t'<<ply<<'\t'<<format_score(r.score)<<'\t'<<r.depth<<'\t'
                 <<r.best.str()<<'\t'<<r.nodes<<'\t'<<(extended?1:0)<<'\t'<<(stopped_soft?1:0)<<'\n';
      }
      hist.push_back(p.key());Undo u;p.make(moves[ply],u);
    }
  }
  std::cout.flush();return std::cin.bad()||!std::cout?5:0;
}
}
