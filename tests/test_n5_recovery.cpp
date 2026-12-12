#include "search.hpp"
#include <iostream>
#include <sstream>
#include <random>
#include <stdexcept>
using namespace bt;

// Pass a production BT-A2 network and pipe "FEN | uci moves" lines on stdin.
int main(int argc, char** argv) {
  if(argc!=2) return 2;
  std::string err;
  auto n=nnue::load_file(argv[1],err);
  if(!n || n->arch!=2 || n->hidden!=256 || n->bucket_scheme!=1 || !nnue::avx2_supported()) return 3;
  int bound=0, w=0;
  for(int j=0;j<256;j++){
    int peak=0;
    for(int k=0;k<n->num_features;k++) peak=std::max(peak,std::abs(int(n->l0w[k*256+j])));
    bound=std::max(bound,std::abs(int(n->l0b[j]))+40*peak);
  }
  for(int i=0;i<8*512;i++) w=std::max(w,std::abs(int(n->l1w[i])));
  long long lane=255LL*255*w*32;
  std::cout<<"acc_bound "<<bound<<" product "<<255*w<<" lane "<<lane<<" scaled "<<(16*lane+2147483648LL)*400<<"\n";
  if(bound>32767 || w*255>32767 || lane>2147483647) return 4;
  Evaluator e;
  e.set_network(n);
  Position p;
  int checked=0, errors=0, lines=0, nulls=0;
  auto check=[&](){
    ++checked;
    int a[2][256]{};
    int material=0;
    for(int c=0;c<2;c++){
      int king=p.king_sq(Color(c))^(56*c);
      int bucket=(king/16)*2+((king%8)/4);
      for(int j=0;j<256;j++) a[c][j]=n->l0b[j];
      for(int sq=0;sq<64;sq++){
        int pc=p.piece_on(sq);
        if(pc==NO_PIECE) continue;
        int val[]={0,3,3,5,9,0};
        if(!c) material+=val[type_of(pc)];
        int f=768*bucket+384*(color_of(pc)!=c)+64*type_of(pc)+(sq^(56*c));
        for(int j=0;j<256;j++) a[c][j]+=n->l0w[f*256+j];
      }
      for(int j=0;j<256;j++) if(a[c][j]!=e.top_acc(c)[j]) ++errors;
    }
    int b=std::min(7,material/8);
    long long total=n->l1b[b];
    for(int j=0;j<512;j++){
      int v=std::clamp(a[int(p.side)^(j/256)][j%256],0,255);
      total+=1LL*v*v*n->l1w[512*b+j];
    }
    int cp=std::clamp(int(total*400/(255*255*64)),-nnue::EVAL_LIMIT,nnue::EVAL_LIMIT);
    if(!e.top_matches_refresh(p)||e.evaluate(p)!=cp) ++errors;
  };
  std::mt19937 rng(39);
  auto play=[&](std::istringstream* pv){
    e.reset(p);
    check();
    std::vector<std::pair<Move,Undo>> undo;
    for(int i=0;i<180;i++){
      if(!p.in_check()){
        Undo u;
        e.push_null(); p.make_null(u); check(); ++nulls;
        p.unmake_null(u); e.pop(); check();
      }
      Move m;
      if(pv){
        std::string s;
        if(!(*pv>>s)) break;
        m=parse_uci_move(p,s);
        if(m==Move()) throw std::invalid_argument(s);
      }else{
        MoveList l;
        generate_legal(p,l);
        if(!l.n) break;
        m=l.m[rng()%l.n];
      }
      Undo u;
      e.push(p,m); p.make(m,u); check();
      undo.emplace_back(m,u);
    }
    while(!undo.empty()){
      auto [m,u]=undo.back(); undo.pop_back();
      p.unmake(m,u); e.pop(); check();
    }
  };
  std::string line;
  while(std::getline(std::cin,line)){
    auto sep=line.find('|');
    if(sep==std::string::npos || !p.set_fen(line.substr(0,sep))) return 5;
    std::istringstream moves(line.substr(sep+1));
    play(&moves); ++lines;
  }
  std::cout<<"critical lines "<<lines<<" checks "<<checked<<"\n";
  for(int i=0;i<256;i++){p=Position(); play(nullptr);}
  std::cout<<"random games 256 total checks "<<checked<<" nulls "<<nulls<<" errors "<<errors<<"\n";
  return errors || !lines;
}
