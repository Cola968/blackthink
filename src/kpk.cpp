// Original retrograde attractor for the three-piece king+pawn vs king graph.
// No imported code, net weights, or tablebase files.
#include "kpk.hpp"
#include "movegen.hpp"
#include <algorithm>
#include <array>
#include <bit>
#include <cstdlib>
#include <cstdint>
#include <limits>
#include <vector>

namespace bt::kpk {
namespace {
constexpr int N = 48 * 64 * 64 * 2;
constexpr int INVALID = -2, UNPROVEN = -1;
constexpr int DRAW_EDGE = -1, WIN_EDGE = -2;
struct State { int k, p, d; bool strong; };
int square_dist(int a, int b) {
  return std::max(std::abs(a%8-b%8),std::abs(a/8-b/8));
}
bool pawn_attacks(int p,int q) {
  return q/8==p/8+1 && std::abs(q%8-p%8)==1;
}
bool legal(State s) {
  return s.k>=0 && s.k<64 && s.d>=0 && s.d<64 && s.p>=8 && s.p<56 &&
         s.k!=s.p && s.d!=s.p && square_dist(s.k,s.d)>1 &&
         (!s.strong || !pawn_attacks(s.p,s.d));
}
int index(State s) { return (((s.p-8)*64+s.k)*64+s.d)*2+int(s.strong); }
State decode(int i) {
  bool strong=i%2; i/=2; int d=i%64; i/=64; int k=i%64; i/=64;
  return {k,i+8,d,strong};
}
bool piece_attacks(PieceType t,int from,int to,int strong_king) {
  int df=to%8-from%8, dr=to/8-from/8;
  if(!df && !dr)return false;
  if(t==KNIGHT)return std::abs(df)*std::abs(dr)==2;
  bool orth=(!df || !dr),diag=std::abs(df)==std::abs(dr);
  if(!((t==ROOK&&orth)||(t==BISHOP&&diag)||(t==QUEEN&&(orth||diag))))return false;
  int sf=(df>0)-(df<0),sr=(dr>0)-(dr<0);
  for(int f=from%8+sf,r=from/8+sr;f!=to%8||r!=to/8;f+=sf,r+=sr)
    if(r*8+f==strong_king)return false;
  return true;
}
// With a safely surviving queen/rook, KQK/KRK is winning. Check for immediate
// stalemate or legal capture first; the defender makes the very next move.
bool promotion_wins(int k,int promo,int defender,PieceType t) {
  bool any=false;
  for(int dr=-1;dr<=1;++dr)for(int df=-1;df<=1;++df) {
    if(!dr&&!df)continue;
    int r=defender/8+dr,f=defender%8+df;
    if(r<0||r>=8||f<0||f>=8)continue;
    int q=r*8+f;
    if(square_dist(q,k)<=1)continue;
    if(q==promo)return false; // legal immediate capture draws
    if(!piece_attacks(t,promo,q,k))any=true;
  }
  if(!any)return piece_attacks(t,promo,defender,k); // mate or stalemate
  return t==QUEEN || t==ROOK;
}
struct Edges { std::array<int,12> e{}; int n=0; void add(int v){e[n++]=v;} };
Edges edges(State s) {
  Edges out;
  int a=s.strong?s.k:s.d;
  for(int dr=-1;dr<=1;++dr)for(int df=-1;df<=1;++df) {
    if(!dr&&!df)continue;
    int r=a/8+dr,f=a%8+df;
    if(r<0||r>=8||f<0||f>=8)continue;
    int b=r*8+f;
    if(s.strong) {
      if(b==s.p||square_dist(b,s.d)<=1)continue;
      out.add(index({b,s.p,s.d,false}));
    } else {
      if(square_dist(b,s.k)<=1)continue;
      if(b==s.p){out.add(DRAW_EDGE);continue;}
      if(pawn_attacks(s.p,b))continue;
      out.add(index({s.k,s.p,b,true}));
    }
  }
  if(s.strong) {
    int b=s.p+8;
    if(b!=s.k&&b!=s.d) {
      if(b>=56) {
        bool wins=false;
        for(auto t:{QUEEN,ROOK,BISHOP,KNIGHT})wins|=promotion_wins(s.k,b,s.d,t);
        out.add(wins?WIN_EDGE:DRAW_EDGE);
      } else {
        out.add(index({s.k,b,s.d,false}));
        if(s.p<16 && b+8!=s.k && b+8!=s.d)out.add(index({s.k,b+8,s.d,false}));
      }
    }
  }
  return out;
}
struct Table {
  std::vector<std::int16_t> d;
  Stats counts;
  Table():d(N,UNPROVEN) {
    std::vector<Edges> graph(N);
    for(int i=0;i<N;++i) {
      State s=decode(i);
      if(!legal(s)){d[i]=INVALID;continue;}
      ++counts.valid;
      graph[i]=edges(s);
      if(!s.strong && graph[i].n==0 && pawn_attacks(s.p,s.d))d[i]=0; // checkmate
    }
    // Synchronous least fixed point: strong needs one winning child; weak must
    // have only winning children. Undiscovered cyclic states are draws.
    auto next=d;
    for(;;) {
      bool changed=false;next=d;
      for(int i=0;i<N;++i) {
        if(d[i]!=UNPROVEN)continue;
        const auto& g=graph[i];
        if(!g.n)continue;
        bool strong=i%2;
        int best=strong?std::numeric_limits<int>::max():0;
        bool any=false,all=true;
        for(int j=0;j<g.n;++j) {
          int e=g.e[j],v=e==WIN_EDGE?0:e==DRAW_EDGE?UNPROVEN:d[e];
          if(v<0){all=false;continue;}
          any=true;
          best=strong?std::min(best,v+1):std::max(best,v+1);
        }
        if((strong&&any)||(!strong&&all)) {next[i]=std::int16_t(best);changed=true;}
      }
      if(!changed)break;
      d.swap(next);
    }
    for(int x:d)if(x>=0){++counts.wins;counts.max_distance=std::max(counts.max_distance,x);}
  }
};
const Table& table(){static const Table t;return t;}
bool unpack(const Position& p, State& s, Color& strong) {
  if(!applicable(p))return false;
  strong=p.pieces(WHITE,PAWN)?WHITE:BLACK;
  int flip=strong==WHITE?0:56;
  s={p.king_sq(strong)^flip,int(std::countr_zero(p.pieces(strong,PAWN)))^flip,p.king_sq(~strong)^flip,p.side==strong};
  return legal(s);
}
}
bool applicable(const Position& p) {
  return std::popcount(p.occupied())==3 && !p.castling &&
         std::popcount(p.pieces(WHITE,PAWN)|p.pieces(BLACK,PAWN))==1 &&
         std::popcount(p.pieces(WHITE,KING))==1 && std::popcount(p.pieces(BLACK,KING))==1;
}
void initialize(){(void)table();}
Stats stats(){return table().counts;}
Result query(int k,int p,int d,bool strong) {
  State s{k,p,d,strong};
  if(!legal(s))return {};
  int dist=table().d[index(s)];
  return {true,dist>=0,dist};
}
Result probe(const Position& p) {
  State s{};Color strong=WHITE;
  if(!unpack(p,s,strong))return {};
  return query(s.k,s.p,s.d,s.strong);
}
Pick pick(const Position& p,const std::vector<Move>& restricted) {
  State s{};Color strong=WHITE;
  if(!unpack(p,s,strong)||p.halfmove>=100)return {};
  auto initial=query(s.k,s.p,s.d,s.strong);
  // Conservative rule-50 guard. A pawn move may reset the counter earlier,
  // but counting every ply is safe and declines ambiguous near-limit wins.
  if(initial.win && p.halfmove+initial.distance>=100)return {};
  Position q=p; MoveList l;generate_legal(q,l);
  Pick out;
  for(Move m:l) {
    if(!restricted.empty()&&std::find(restricted.begin(),restricted.end(),m)==restricted.end())continue;
    Result child;
    if(m.is_promo()) {
      int to=m.to()^(strong==WHITE?0:56);
      child={true,promotion_wins(s.k,to,s.d,m.promo_type()),0};
    } else {
      Undo u;q.make(m,u);
      if(q.insufficient_material())child={true,false,-1};
      else child=probe(q);
      int clock=q.halfmove;
      q.unmake(m,u);
      if(child.win && clock+child.distance>=100) return {}; // decline uncertain restricted alternatives
    }
    if(!child.valid)return {};
    int wdl=child.win?(s.strong?1:-1):0;
    int dist=child.win?child.distance+1:-1;
    if(!out.valid||wdl>out.wdl||(wdl==1&&out.wdl==1&&dist<out.distance)||
         (wdl==-1&&out.wdl==-1&&dist>out.distance))
      out={true,m,wdl,dist};
  }
  return out;
}
}
