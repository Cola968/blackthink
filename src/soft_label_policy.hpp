#pragma once
#include <algorithm>
#include <cmath>
#include <string>
#include <vector>
#include "search.hpp"
#include "movegen.hpp"
namespace bt::soft_pilot {
struct Outcome { SearchResult result; bool extended=false,stopped_soft=false; };
inline Outcome search_position(Search& search, Position& p,const std::vector<U64>& hist,const std::string& mode) {
  const bool scout=mode=="spike-scout";
  const bool rapid=mode=="spike-rapid";
  const bool yield=mode=="spike-yield"||rapid;
  const bool narrow=mode=="spike-narrow"||mode=="spike-predict"||yield||scout;
  const bool predict=mode=="spike-predict"||yield||scout;
  const bool spiked=mode=="spike"||narrow;
  search.stop=false;search.pondering=false;
        Limits lim;lim.nodes=mode=="warm7"?14000:mode=="hard7"?7000:spiked?20000:40000;
        MoveList legal;generate_legal(p,legal);
        if(!legal.n)return {};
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
          // Scout is opt-in; promote to the full spike whenever shallow
          // iterations disagree. Never use unfinished iteration scores.
          if(scout&&r.depth>=5&&had)risk|=jump>=85||fail_low||(changed&&jump>=45);
          last=r.best;last_score=r.score;
          const auto delta=nodes-prev_nodes;
          // Predict large iteration cost only for a stable, safe position.
          // It is a heuristic, not a bound; a 20k hard cap remains enforced.
          const double growth=prev_delta?std::clamp(double(delta)/double(prev_delta),1.5,4.0):2.5;
          prev_delta=delta;prev_nodes=nodes;
          const bool protect=narrow
            ? risk||r.depth<5||r.best.is_promo()||std::abs(r.score)>=VALUE_MATE_BOUND
            : risk||stable<1||r.depth<6||r.best.is_capture()||r.best.is_promo()||std::abs(r.score)>=VALUE_MATE_BOUND;
          // Captures cannot enter the quiet training pack. Save work only
          // when a completed move has remained stable and no risk guard fired.
          // This still changes the following game trajectory: experimental only.
          if(yield&&!protect&&!extended&&stable>=2&&r.depth>=5&&nodes>=3000&&r.best.is_capture()){
            stopped_soft=true;return true;
          }
          if(scout&&!protect&&!extended&&stable>=2&&r.depth>=5&&nodes>=2200
              &&std::abs(r.score)<=850&& !r.best.is_capture()){
            Position next=p;Undo u;next.make(r.best,u);
            if(!next.in_check()){stopped_soft=true;return true;}
          }
          const bool forecast=predict&&!protect&&!extended&&stable>=1&&r.depth>=6&&nodes>=(rapid?3000u:4500u)
              &&nodes+growth*delta>(rapid?8500u:12500u);
          const auto soft_limit=scout?7000u:rapid?4500u:mode=="spike"?6500u:7000u;
          if(nodes<soft_limit&&!forecast)return false;
          if(spiked&&(extended||protect||(scout&&stable<2))){
            extended=true;return false;
          }
          stopped_soft=true;return true;
        };
        auto r=search.run(p,hist,lim,{},false,observer);
  return {r,extended,stopped_soft};
}
}
