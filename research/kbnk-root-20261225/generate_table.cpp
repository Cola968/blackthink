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
struct S{int a,b,c,d,t;};
int x(int s){return s%8;}int y(int s){return s/8;}
bool adj(int a,int b){return std::max(std::abs(x(a)-x(b)),std::abs(y(a)-y(b)))<=1;}
int sym[8][64],aid[64];std::vector<int> amin,trans[64];
int raw(S s){return ((((s.t*int(amin.size())+aid[s.a])*64+s.b)*64+s.c)*64+s.d);}
S dec(int id){int d=id%64;id/=64;int c=id%64;id/=64;int b=id%64;id/=64;int a=amin[id%amin.size()];return {a,b,c,d,int(id/amin.size())};}
int canon(S s){int best=2147483647;for(int z:trans[s.a])best=std::min(best,raw({sym[z][s.a],sym[z][s.b],sym[z][s.c],sym[z][s.d],s.t}));return best;}
bool bishop(int c,int b,int a,int d){int dx=x(b)-x(c),dy=y(b)-y(c);if(!dx||std::abs(dx)!=std::abs(dy))return false;
 int ux=(dx>0)-(dx<0),uy=(dy>0)-(dy<0);
 for(int i=x(c)+ux,j=y(c)+uy;i!=x(b)||j!=y(b);i+=ux,j+=uy){int s=i+8*j;if(s==a||s==d)return false;}return true;}
bool knight(int c,int b){int dx=std::abs(x(c)-x(b)),dy=std::abs(y(c)-y(b));return dx*dy==2;}
bool attack(S s){return bishop(s.c,s.b,s.a,s.d)||knight(s.d,s.b);}
bool legal(S s){return !adj(s.a,s.b)&&s.a!=s.c&&s.a!=s.d&&s.b!=s.c&&s.b!=s.d&&s.c!=s.d&&!(s.t==0&&attack(s));}
struct Edge{int dst,from,to;};
void moves(S s,std::vector<Edge>& m){
 m.clear();auto add=[&](S next,int from,int to){if(!legal(next))throw std::runtime_error("generated illegal");m.push_back({canon(next),from,to});};
 if(s.t==0){
  for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++)if(dx||dy){int i=x(s.a)+dx,j=y(s.a)+dy;if(i<0||j<0||i>7||j>7)continue;int z=i+8*j;if(z==s.c||z==s.d||adj(z,s.b))continue;add({z,s.b,s.c,s.d,1},s.a,z);}
  for(int dx:{-1,1})for(int dy:{-1,1})for(int i=x(s.c)+dx,j=y(s.c)+dy;i>=0&&j>=0&&i<8&&j<8;i+=dx,j+=dy){int z=i+8*j;if(z==s.a||z==s.b||z==s.d)break;add({s.a,s.b,z,s.d,1},s.c,z);}
  for(int dx:{-2,-1,1,2})for(int dy:{-2,-1,1,2})if(std::abs(dx*dy)==2){int i=x(s.d)+dx,j=y(s.d)+dy;if(i<0||j<0||i>7||j>7)continue;int z=i+8*j;if(z==s.a||z==s.b||z==s.c)continue;add({s.a,s.b,s.c,z,1},s.d,z);}
 }else{
  for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++)if(dx||dy){int i=x(s.b)+dx,j=y(s.b)+dy;if(i<0||j<0||i>7||j>7)continue;int z=i+8*j;if(adj(z,s.a))continue;
    if(z==s.c){if(!knight(s.d,z))m.push_back({-1,s.b,z});continue;}
    if(z==s.d){if(!bishop(s.c,z,s.a,-1))m.push_back({-1,s.b,z});continue;}
    S n={s.a,z,s.c,s.d,0};if(attack(n))continue;add(n,s.b,z);
  }
 }
}
std::string sq(int s){return std::string{char('a'+x(s)),char('1'+y(s))};}
std::string fen(S s){std::string result;for(int j=7;j>=0;j--){int n=0;for(int i=0;i<8;i++){int z=i+8*j;char v=z==s.a?'K':z==s.b?'k':z==s.c?'B':z==s.d?'N':0;if(!v)n++;else{if(n){result+=char('0'+n);n=0;}result+=v;}}if(n)result+=char('0'+n);if(j)result+='/';}return result+(s.t?" b - - 0 1":" w - - 0 1");}
int main(){
 std::fill(aid,aid+64,-1);
 for(int z=0;z<8;z++)for(int s=0;s<64;s++){int a=x(s),b=y(s);if(z&1)std::swap(a,b);if(z&2)a=7-a;if(z&4)b=7-b;sym[z][s]=a+8*b;}
 for(int s=0;s<64;s++){int mn=64;for(int z=0;z<8;z++)mn=std::min(mn,sym[z][s]);if(mn==s){aid[s]=amin.size();amin.push_back(s);}for(int z=0;z<8;z++)if(sym[z][s]==mn)trans[s].push_back(z);}
 if(amin.size()!=10)throw std::runtime_error("canonical kings");
 int N=2*amin.size()*64*64*64;std::vector<std::vector<int>> parents(N);std::vector<int16_t>d(N,-2);std::vector<uint8_t>remaining(N);std::queue<int>todo;int legal_n=0,mates=0;uint64_t edges=0;std::vector<Edge> m;m.reserve(32);
 for(int id=0;id<N;id++){
  S s=dec(id);if(!legal(s)||canon(s)!=id)continue;legal_n++;d[id]=-1;moves(s,m);remaining[id]=m.size();if(s.t&&m.empty()&&attack(s)){d[id]=0;todo.push(id);mates++;}
  for(auto e:m)if(e.dst>=0){parents[e.dst].push_back(id);edges++;}
 }
 std::cout<<"built "<<legal_n<<" legal canonical states "<<edges<<" edges"<<std::endl;
 while(!todo.empty()){int id=todo.front();todo.pop();for(int par:parents[id])if(d[par]<0){if(!dec(par).t||--remaining[par]==0){d[par]=d[id]+1;todo.push(par);}}}
 int win=0,draw=0,maxd=0;
 for(int id=0;id<N;id++){
  if(d[id]==-2)continue;
  S s=dec(id);moves(s,m);for(auto e:m)if(e.dst>=0&&d[e.dst]==-2)throw std::runtime_error("bad canonical successor");
  if(d[id]<0){draw++;if(!s.t){for(auto e:m)if(e.dst>=0&&d[e.dst]>=0)throw std::runtime_error("draw strong win edge");}
   else if(!m.empty()){bool escape=false;for(auto e:m)if(e.dst<0||d[e.dst]<0)escape=true;if(!escape)throw std::runtime_error("draw weak forced win");}continue;}
  win++;maxd=std::max(maxd,int(d[id]));if(!d[id])continue;int wanted=s.t?0:100000;
  for(auto e:m){int z=e.dst<0?-1:d[e.dst];if(s.t){if(z<0)throw std::runtime_error("win weak draw edge");wanted=std::max(wanted,z);}else if(z>=0)wanted=std::min(wanted,z);}
  if(wanted+1!=d[id])throw std::runtime_error("minimax recurrence");
 }
 std::ofstream table("TABLE.i16",std::ios::binary);table.write(reinterpret_cast<const char*>(d.data()),d.size()*sizeof(int16_t));if(!table)throw std::runtime_error("table output");
 std::ofstream report("ORACLE-SUMMARY.tsv"),out("ORACLE.tsv");
 report<<"legal_canonical\twin\tdraw\tterminal_mates\tmax_dtm\tedges\n"<<legal_n<<'\t'<<win<<'\t'<<draw<<'\t'<<mates<<'\t'<<maxd<<'\t'<<edges<<'\n';
 out<<"piece\tstm\tfen\tdtm\tmoves\n";std::mt19937 gen(202612251705);
 for(int side=0;side<2;side++)for(int bin=0;bin<3;bin++){
   std::vector<int> list;
   for(int i=0;i<N;i++)if(d[i]>0&&dec(i).t==side&&std::min(2,(d[i]-1)*3/maxd)==bin) list.push_back(i);
   std::shuffle(list.begin(),list.end(),gen);if(list.size()<12)throw std::runtime_error("short bin");
   for(int k=0;k<12;k++){int i=list[k];S s=dec(i);out<<"BN\t"<<side<<'\t'<<fen(s)<<'\t'<<d[i]<<'\t';moves(s,m);bool first=true;for(auto e:m){if(!first)out<<',';first=false;out<<sq(e.from)+sq(e.to)<<':'<<(e.dst<0?-1:d[e.dst]);}out<<'\n';}
 }
}
