// Independent KPK reachability solver: white owns one pawn; no 50-move limit.
// Win means white can force promotion into a won KQK/KRK or checkmate.
#include <array>
#include <cassert>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;
constexpr int N=2*64*64*48, WIN=-1,DRAW=-2;
struct S{int side,w,b,p;};
int id(S s){return (((s.side*64+s.w)*64+s.b)*48+s.p-8);}
S dec(int x){int p=x%48+8;x/=48;int b=x%64;x/=64;int w=x%64;return {x/64,w,b,p};}
int f(int s){return s%8;} int r(int s){return s/8;}
bool adj(int a,int b){return abs(f(a)-f(b))<=1&&abs(r(a)-r(b))<=1;}
bool pawn(int p,int q){return r(q)==r(p)+1&&abs(f(q)-f(p))==1;}
bool valid(S s){return s.p>=8&&s.p<56&&s.w!=s.p&&s.b!=s.p&&!adj(s.w,s.b)&&!(s.side==0&&pawn(s.p,s.b));}
bool occupy(int q,int w,int b,int p){return q==w||q==b||q==p;}
bool attack_slider(int from,int to,int wk,bool queen){int dx=f(to)-f(from),dy=r(to)-r(from); if(dx==0&&dy==0)return true; if(dx&&dy&&(!queen||abs(dx)!=abs(dy)))return false; int sx=(dx>0)-(dx<0),sy=(dy>0)-(dy<0);for(int x=f(from)+sx,y=r(from)+sy;x!=f(to)||y!=r(to);x+=sx,y+=sy)if(y*8+x==wk)return false;return true;}
// After Q/R promotion, draw if black can immediately take the piece or is stalemated.
bool promotion_win(int wk,int bk,int dest,bool queen){bool check=attack_slider(dest,bk,wk,queen),legal=false;for(int dy=-1;dy<=1;++dy)for(int dx=-1;dx<=1;++dx){if(!dx&&!dy)continue;int x=f(bk)+dx,y=r(bk)+dy;if(x<0||x>7||y<0||y>7)continue;int q=y*8+x;if(adj(wk,q))continue;if(q==dest)return false;if(!attack_slider(dest,q,wk,queen))legal=true;}return legal||check;}
vector<int> successors(S s){vector<int> v;int k=s.side?s.b:s.w,other=s.side?s.w:s.b;for(int dy=-1;dy<=1;++dy)for(int dx=-1;dx<=1;++dx){if(!dx&&!dy)continue;int x=f(k)+dx,y=r(k)+dy;if(x<0||x>7||y<0||y>7)continue;int q=y*8+x;if(adj(other,q))continue;if(s.side){if(q==s.p){v.push_back(DRAW);continue;}if(pawn(s.p,q))continue;v.push_back(id({0,s.w,q,s.p}));}else if(q!=s.p){v.push_back(id({1,q,s.b,s.p}));}}
if(!s.side){int q=s.p+8;if(!occupy(q,s.w,s.b,s.p)){if(q>=56){v.push_back(promotion_win(s.w,s.b,q,true)?WIN:DRAW);v.push_back(promotion_win(s.w,s.b,q,false)?WIN:DRAW);}else{v.push_back(id({1,s.w,s.b,q}));if(r(s.p)==1&&!occupy(q+8,s.w,s.b,s.p))v.push_back(id({1,s.w,s.b,q+8}));}}}return v;}
int main(int argc,char**argv){if(argc==2&&string(argv[1])=="moves"){int x;while(cin>>x){auto s=dec(x);if(!valid(s)){cout<<x<<" invalid\n";continue;}cout<<x;for(int a:successors(s))cout<<" "<<a;cout<<"\n";}return 0;}
assert(argc==2);vector<vector<int>> parents(N);vector<uint8_t> states(N,2),remaining(N,0);queue<int> q; int total=0;uint64_t edges=0;
for(int i=0;i<N;++i){auto s=dec(i);if(!valid(s))continue;++total;states[i]=0;auto v=successors(s);remaining[i]=v.size();bool forced=false;for(int a:v){++edges;if(a>=0){assert(valid(dec(a)));parents[a].push_back(i);}else if(a==WIN&&s.side==0)forced=true;}if(s.side&&v.empty()&&pawn(s.p,s.b))forced=true;if(forced){states[i]=1;q.push(i);}}
while(!q.empty()){int k=q.front();q.pop();for(int p:parents[k]){if(states[p])continue;auto s=dec(p);if(!s.side||--remaining[p]==0){states[p]=1;q.push(p);}}}
// Bellman check at fixed point, including draw-causing transitions.
int wins=0;for(int i=0;i<N;++i)if(states[i]!=2){auto s=dec(i);auto v=successors(s);bool rhs=s.side?(!v.empty()||pawn(s.p,s.b)):false;for(int a:v){bool w=a==WIN||(a>=0&&states[a]==1);if(s.side)rhs=rhs&&w;else rhs=rhs||w;}assert(rhs==(states[i]==1));wins+=states[i]==1;}ofstream o(argv[1],ios::binary);o.write((char*)states.data(),states.size());assert(o.good());cout<<"total "<<total<<" wins "<<wins<<" draws "<<total-wins<<" edges "<<edges<<"\n";}
