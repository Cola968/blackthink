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
#include "soft_label_policy.hpp"

namespace bt::soft_pilot {
// Diagnostic, replay-only: one complete legal trajectory per line,
// game_id TAB move move ... . Never used by production selfplay/labeling.
// Fresh and warm policies replay identical trajectories and repetition history.
inline int run(int argc,char** argv){
  if(argc!=6){std::cerr<<"label-soft-pilot NET HASH MODE OPENING_PLIES\n";return 2;}
  const std::string mode=argv[4];
  const bool narrow=mode=="spike-narrow"||mode=="spike-predict"||mode=="spike-yield"||mode=="spike-rapid";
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
        MoveList legal;generate_legal(p,legal);
        if(!legal.n)break;
        const auto outcome=search_position(*search,p,hist,mode);
        const auto& r=outcome.result;
        const bool extended=outcome.extended,stopped_soft=outcome.stopped_soft;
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
