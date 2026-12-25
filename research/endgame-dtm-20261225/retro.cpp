#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <queue>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>
constexpr int N=2*64*64*64;
struct S{int a,b,c,t;};
int enc(S s){return (((s.t*64+s.a)*64+s.b)*64+s.c);}
S dec(int x){int c=x%64;x/=64;int b=x%64;x/=64;int a=x%64;return {a,b,c,x/64};}
int x(int s){return s%8;}int y(int s){return s/8;}
bool adj(int a,int b){return std::max(std::abs(x(a)-x(b)),std::abs(y(a)-y(b)))<=1;}
bool attack(int c,int b,int a,bool queen){
 int dx=x(b)-x(c),dy=y(b)-y(c);if(!dx&&!dy)return false;
 if(dx&&dy&&(!queen||std::abs(dx)!=std::abs(dy)))return false;
 int ux=(dx>0)-(dx<0),uy=(dy>0)-(dy<0);
 for(int i=x(c)+ux,j=y(c)+uy;i!=x(b)||j!=y(b);i+=ux,j+=uy)
  if(i+8*j==a)return false;
 return true;
}
bool legal(S s,bool q){return s.a!=s.c&&s.b!=s.c&&!adj(s.a,s.b)&&!(s.t==0&&attack(s.c,s.b,s.a,q));}
std::string sq(int s){return std::string{char('a'+x(s)),char('1'+y(s))};}
struct Edge{int dst;std::string move;};
std::vector<Edge> moves(S s,bool q){
 std::vector<Edge> m;auto add=[&](S next,int from,int to){if(!legal(next,q))throw std::runtime_error("generated illegal");m.push_back({enc(next),sq(from)+sq(to)});};
 if(s.t==0){
  for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++)if(dx||dy){
   int i=x(s.a)+dx,j=y(s.a)+dy;if(i<0||j<0||i>7||j>7)continue;int z=i+8*j;
   if(z==s.c||adj(z,s.b))continue;add({z,s.b,s.c,1},s.a,z);
  }
  for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++)if((dx||dy)&&(q||!dx||!dy)){
   for(int i=x(s.c)+dx,j=y(s.c)+dy;i>=0&&j>=0&&i<8&&j<8;i+=dx,j+=dy){
    int z=i+8*j;if(z==s.a||z==s.b)break;add({s.a,s.b,z,1},s.c,z);
   }
  }
 }else{
  for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++)if(dx||dy){
   int i=x(s.b)+dx,j=y(s.b)+dy;if(i<0||j<0||i>7||j>7)continue;int z=i+8*j;
   if(adj(z,s.a))continue;
   if(z==s.c){m.push_back({-1,sq(s.b)+sq(z)});continue;}
   if(attack(s.c,z,s.a,q))continue;add({s.a,z,s.c,0},s.b,z);
  }
 }
 return m;
}
std::string fen(S s,bool q){std::string result;for(int j=7;j>=0;j--){int n=0;for(int i=0;i<8;i++){int sq=i+8*j;char v=sq==s.a?'K':sq==s.b?'k':sq==s.c?(q?'Q':'R'):0;if(!v)n++;else{if(n){result+=char('0'+n);n=0;}result+=v;}}if(n)result+=char('0'+n);if(j)result+='/';}return result+(s.t?" b - - 0 1":" w - - 0 1");}
int main(){
 std::ofstream out("ORACLE.tsv"),report("ORACLE-SUMMARY.tsv");
 out<<"piece\tstm\tfen\tdtm\tmoves\n";report<<"piece\tlegal\twinning\tdraw\tterminal_mates\tmax_dtm\n";
 for(bool q:{false,true}){
  std::vector<std::vector<int>> parents(N);std::vector<int> d(N,-2),remaining(N,0);std::queue<int> todo;int legal_n=0,mates=0;
  for(int id=0;id<N;id++){
   S s=dec(id);if(!legal(s,q))continue;legal_n++;d[id]=-1;
   auto mv=moves(s,q);remaining[id]=mv.size();
   if(s.t&&mv.empty()&&attack(s.c,s.b,s.a,q)){d[id]=0;todo.push(id);mates++;}
   for(auto e:mv)if(e.dst>=0)parents[e.dst].push_back(id);
  }
  while(!todo.empty()){
   int id=todo.front();todo.pop();
   for(int par:parents[id]){
    if(d[par]>=0)continue;
    // White strong side minimizes DTM, black maximizes; unresolved capture to bare kings stays draw.
    if(dec(par).t==0||--remaining[par]==0){d[par]=d[id]+1;todo.push(par);}
   }
  }
  int win=0,draw=0,maxd=0;
  for(int id=0;id<N;id++){
   if(d[id]==-2)continue;
   if(d[id]<0){draw++;auto m=moves(dec(id),q);if(dec(id).t==0){for(auto e:m)if(e.dst>=0&&d[e.dst]>=0)throw std::runtime_error("draw strong win edge");}
    else if(!m.empty()){bool escape=false;for(auto e:m)if(e.dst<0||d[e.dst]<0)escape=true;if(!escape)throw std::runtime_error("draw weak forced win");}continue;}
   win++;maxd=std::max(maxd,d[id]);if(!d[id])continue;
   auto m=moves(dec(id),q);int wanted=dec(id).t?0:100000;
   for(auto e:m){int z=e.dst<0?-1:d[e.dst];if(dec(id).t){if(z<0)throw std::runtime_error("win weak draw edge");wanted=std::max(wanted,z);}else if(z>=0)wanted=std::min(wanted,z);}
   if(wanted+1!=d[id])throw std::runtime_error("minimax recurrence");
  }
  report<<(q?'Q':'R')<<'\t'<<legal_n<<'\t'<<win<<'\t'<<draw<<'\t'<<mates<<'\t'<<maxd<<'\n';
  std::mt19937 gen(20261225+(q?1:0));
  for(int side=0;side<2;side++)for(int bin=0;bin<3;bin++){
   std::vector<int> list;
   for(int i=0;i<N;i++)if(d[i]>0&&dec(i).t==side&&std::min(2,(d[i]-1)*3/maxd)==bin) list.push_back(i);
   std::shuffle(list.begin(),list.end(),gen);if(list.size()<8)throw std::runtime_error("short bin");
   for(int k=0;k<8;k++){int i=list[k];S s=dec(i);out<<(q?'Q':'R')<<'\t'<<side<<'\t'<<fen(s,q)<<'\t'<<d[i]<<'\t';
    bool first=true;for(auto e:moves(s,q)){if(!first)out<<',';first=false;out<<e.move<<':'<<(e.dst<0?-1:d[e.dst]);}out<<'\n';
   }
  }
 }
}
