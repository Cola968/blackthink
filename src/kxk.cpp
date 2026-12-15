// Original finite-state retrograde solver for king + queen/rook vs king.
#include "kxk.hpp"
#include "movegen.hpp"
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <cstdlib>
#include <limits>
#include <vector>
namespace bt::kxk {
namespace {
constexpr int N=64*64*64*2,INVALID=-2,UNKNOWN=-1,DRAW_EDGE=-1;
struct State {int k,m,d;bool strong;};
int dist(int a,int b){return std::max(std::abs(a/8-b/8),std::abs(a%8-b%8));}
bool attacks(int from,int to,int blocker,PieceType type){
 int df=to%8-from%8,dr=to/8-from/8;
 if(!df&&!dr)return false;
 if(df&&dr&&(type!=QUEEN||std::abs(df)!=std::abs(dr)))return false;
 int sf=(df>0)-(df<0),sr=(dr>0)-(dr<0);
 for(int f=from%8+sf,r=from/8+sr;f!=to%8||r!=to/8;f+=sf,r+=sr)
   if(r*8+f==blocker)return false;
 return true;
}
bool legal(State s,PieceType t){
 return s.k>=0&&s.k<64&&s.m>=0&&s.m<64&&s.d>=0&&s.d<64&&
   s.k!=s.m&&s.d!=s.m&&dist(s.k,s.d)>1&&
   (!s.strong||!attacks(s.m,s.d,s.k,t));
}
int index(State s){return (((s.m*64+s.k)*64+s.d)*2+int(s.strong));}
State decode(int i){bool s=i%2;i/=2;int d=i%64;i/=64;int k=i%64;i/=64;return{k,i,d,s};}
struct Edges{std::array<int,36> e{};int n=0;void add(int x){e[n++]=x;}};
Edges edges(State s,PieceType type){
 Edges out;int a=s.strong?s.k:s.d;
 for(int dr=-1;dr<=1;++dr)for(int df=-1;df<=1;++df){
  if(!dr&&!df)continue;
  int r=a/8+dr,f=a%8+df;if(r<0||r>=8||f<0||f>=8)continue;int b=r*8+f;
  if(s.strong){if(b!=s.m&&dist(b,s.d)>1)out.add(index({b,s.m,s.d,false}));}
  else {if(dist(b,s.k)<=1)continue;if(b==s.m){out.add(DRAW_EDGE);continue;}
    if(!attacks(s.m,b,s.k,type))out.add(index({s.k,s.m,b,true}));}
 }
 if(s.strong)for(int dr=-1;dr<=1;++dr)for(int df=-1;df<=1;++df){
  if((!dr&&!df)||(type==ROOK&&dr&&df))continue;
  int r=s.m/8+dr,f=s.m%8+df;
  for(;r>=0&&r<8&&f>=0&&f<8;r+=dr,f+=df){int b=r*8+f;if(b==s.k||b==s.d)break;
    out.add(index({s.k,b,s.d,false}));}
 }
 return out;
}
struct Table{
 std::vector<std::int16_t> d;
 Stats counts;
 explicit Table(PieceType t):d(N,UNKNOWN){
  std::vector<Edges> graph(N);
  for(int i=0;i<N;++i){
   auto s=decode(i);if(!legal(s,t)){d[i]=INVALID;continue;}++counts.valid;graph[i]=edges(s,t);
   if(!s.strong&&!graph[i].n&&attacks(s.m,s.d,s.k,t))d[i]=0;
  }
  auto next=d;
  for(;;){
   bool changed=false;next=d;
   for(int i=0;i<N;++i){
    if(d[i]!=UNKNOWN||!graph[i].n)continue;bool strong=i%2,any=false,all=true;
    int best=strong?std::numeric_limits<int>::max():0;
    for(int j=0;j<graph[i].n;++j){int edge=graph[i].e[j],v=edge==DRAW_EDGE?UNKNOWN:d[edge];
      if(v<0){all=false;continue;}any=true;
      best=strong?std::min(best,v+1):std::max(best,v+1);}
    if((strong&&any)||(!strong&&all)){next[i]=std::int16_t(best);changed=true;}
   }
   if(!changed)break;
   d.swap(next);
  }
  for(int x:d)if(x>=0){++counts.wins;counts.max_distance=std::max(counts.max_distance,x);}
 }
};
const Table& table(PieceType t){if(t==QUEEN){static const Table q(QUEEN);return q;}static const Table r(ROOK);return r;}
bool unpack(const Position& p,State& s,Color& strong,PieceType& type){
 if(!applicable(p))return false;
 type=(p.pieces(WHITE,QUEEN)|p.pieces(BLACK,QUEEN))?QUEEN:ROOK;
 strong=p.pieces(WHITE,type)?WHITE:BLACK;
 s={p.king_sq(strong),int(std::countr_zero(p.pieces(strong,type))),p.king_sq(~strong),p.side==strong};
 return legal(s,type);
}
}
bool applicable(const Position& p){
 return std::popcount(p.occupied())==3&&!p.castling&&
 std::popcount(p.pieces(WHITE,QUEEN)|p.pieces(BLACK,QUEEN)|p.pieces(WHITE,ROOK)|p.pieces(BLACK,ROOK))==1&&
 std::popcount(p.pieces(WHITE,KING))==1&&std::popcount(p.pieces(BLACK,KING))==1;
}
void initialize(){(void)table(QUEEN);(void)table(ROOK);}
Stats stats(PieceType t){return t==QUEEN||t==ROOK?table(t).counts:Stats{};}
Result query(int k,int m,int d,bool strong,PieceType t){
 State s{k,m,d,strong};if((t!=QUEEN&&t!=ROOK)||!legal(s,t))return{};
 int v=table(t).d[index(s)];return{true,v>=0,v};
}
Result probe(const Position& p){State s{};Color c=WHITE;PieceType t=NO_PT;if(!unpack(p,s,c,t))return{};return query(s.k,s.m,s.d,s.strong,t);}
Pick pick(const Position& p,const std::vector<Move>& restricted){
 State s{};Color c=WHITE;PieceType t=NO_PT;if(!unpack(p,s,c,t)||p.halfmove>=100)return{};
 auto start=query(s.k,s.m,s.d,s.strong,t);
 if(start.win&&p.halfmove+start.distance>=100)return{};
 Position q=p;MoveList moves;generate_legal(q,moves);Pick out;
 for(Move m:moves){
  if(!restricted.empty()&&std::find(restricted.begin(),restricted.end(),m)==restricted.end())continue;
  Undo u;q.make(m,u);auto r=q.insufficient_material()?Result{true,false,-1}:probe(q);int clock=q.halfmove;q.unmake(m,u);
  if(!r.valid|| (r.win&&clock+r.distance>=100))return{};
  int wdl=r.win?(s.strong?1:-1):0,dtm=r.win?r.distance+1:-1;
  if(!out.valid||wdl>out.wdl||(wdl==1&&dtm<out.distance)||(wdl==-1&&out.wdl==-1&&dtm>out.distance))
    out={true,m,wdl,dtm};
 }
 return out;
}
}
