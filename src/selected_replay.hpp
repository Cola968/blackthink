#pragma once
#include <charconv>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
#include <set>
#include "soft_label_policy.hpp"
#include "btdata_native.hpp"
#include "uci.hpp"

namespace bt::selected_replay {
// game-id TAB full legal trajectory TAB increasing ply:n or ply:d selections.
// n=narrow, d=40k hard, r=rapid, q=scout (experimental). Only selected plies invoke search.
// Each result contains a fresh teacher score, or an explicit rejected record.
inline bool number(std::string_view s,unsigned& n){
  auto r=std::from_chars(s.data(),s.data()+s.size(),n);
  return r.ec==std::errc{}&&r.ptr==s.data()+s.size();
}
inline int run(int argc,char** argv){
  if(argc<4){std::cerr<<"label-selected NET HASH [NAME=VALUE ...]\n";return 2;}
  unsigned hash=0;if(!number(argv[3],hash)||hash<1||hash>256)return 2;
  SearchParams params;std::set<std::string> seen;
  for(int i=4;i<argc;++i){std::string arg=argv[i];auto eq=arg.find('=');if(eq==std::string::npos)return 2;
    auto key=arg.substr(0,eq),value=arg.substr(eq+1);int v=0;
    auto r=std::from_chars(value.data(),value.data()+value.size(),v);
    if(r.ec!=std::errc{}||r.ptr!=value.data()+value.size()||!seen.insert(key).second||!set_search_parameter(params,key,v))return 2;
  }
  std::string err;auto net=nnue::load_file(argv[2],err);if(!net){std::cerr<<err<<'\n';return 2;}
  auto search=std::make_unique<Search>(hash);search->params=params;search->apply_params();search->ev_.set_network(net);
  std::string line;unsigned previous=0;bool first=true;
  while(std::getline(std::cin,line)){
    auto a=line.find('\t'),b=a==std::string::npos?a:line.find('\t',a+1);
    unsigned id=0;if(a==std::string::npos||b==std::string::npos||!number(std::string_view(line).substr(0,a),id)||(!first&&id<=previous))return 3;
    first=false;previous=id;
    std::istringstream ms(line.substr(a+1,b-a-1)),ss(line.substr(b+1));std::string token;
    std::vector<Move> moves;Position check;
    while(ms>>token){auto m=parse_uci_move(check,token);if(m==Move()||moves.size()>=512)return 3;moves.push_back(m);Undo u;check.make(m,u);}
    std::vector<std::pair<unsigned,char>> wanted;
    while(ss>>token){auto sep=token.find(':');unsigned p=0;
      if(sep==std::string::npos||sep+2!=token.size()||!number(std::string_view(token).substr(0,sep),p)||p>=moves.size()||(!wanted.empty()&&p<=wanted.back().first)||(token.back()!='n'&&token.back()!='d'&&token.back()!='r'&&token.back()!='q'))return 3;
      wanted.emplace_back(p,token.back());
    }
    if(wanted.empty())return 3;
    Position pos;std::vector<U64> hist;search->clear();std::size_t next=0;
    for(unsigned ply=0;ply<moves.size()&&next<wanted.size();++ply){
      if(ply==wanted[next].first){
        if(pos.in_check()||moves[ply].is_capture()||moves[ply].is_promo()||pos.halfmove>=100)return 3;
        char mode=wanted[next++].second;search->stop=false;search->pondering=false;
        Limits lim;lim.nodes=40000;
        auto r=mode=='d'?search->run(pos,hist,lim):soft_pilot::search_position(*search,pos,hist,mode=='q'?"spike-scout":mode=='r'?"spike-rapid":"spike-narrow").result;
        MoveList legal;generate_legal(pos,legal);bool ok=false;for(auto m:legal)if(m==r.best)ok=true;
        if(!ok||r.depth<1)return 4;
        std::string rec="-";
        if(r.score>=-1000&&r.score<=1000&&!r.best.is_capture()&&!r.best.is_promo()){
          static constexpr char hex[]="0123456789abcdef";
          auto raw=data::pack(pos,r.score,id);rec.clear();rec.reserve(64);
          for(auto x:raw){rec+=hex[x>>4];rec+=hex[x&15];}
        }
        std::cout<<id<<'\t'<<ply<<'\t'<<mode<<'\t'<<format_score(r.score)<<'\t'<<r.depth<<'\t'<<r.best.str()<<'\t'<<r.nodes<<'\t'<<rec<<'\n';
      }
      hist.push_back(pos.key());Undo u;pos.make(moves[ply],u);
    }
    if(next!=wanted.size())return 4;
  }
  std::cout.flush();return std::cin.bad()||!std::cout?5:0;
}
}
