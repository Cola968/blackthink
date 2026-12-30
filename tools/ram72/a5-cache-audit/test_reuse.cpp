#include "nnue.hpp"
#include "position.hpp"
#include <vector>
#include <fstream>
#include <random>
#include <cstdio>
#include <cstdlib>
using namespace bt;using namespace bt::nnue;
void ck(bool b,const char* s){if(!b){std::fprintf(stderr,"FAIL %s\n",s);std::exit(1);}}
void test(const Position& p,const ThreatState* source){
 ThreatState f{},r{};
 threat_state(p,f);threat_state_reuse(p,r,source);
 ck(f.occ==r.occ && f.flip[0]==r.flip[0]&&f.flip[1]==r.flip[1],"occ/flips");
 for(U64 x=f.occ;x;x&=x-1){int s=__builtin_ctzll(x);ck(f.piece[s]==r.piece[s]&&f.att[s]==r.att[s],"piece/att");}
 for(bool two:{false,true}){
  ThreatDelta a,b;bool ra=threat_delta(source,f,two,a),rb=threat_delta(source,r,two,b);
  ck(ra==rb&&a.n_add==b.n_add&&a.n_sub==b.n_sub,"delta sizes/status");
  for(int side=0;side<2;++side){
   for(int i=0;i<a.n_add;++i)ck(a.add[side][i]==b.add[side][i],"delta add");
   for(int i=0;i<a.n_sub;++i)ck(a.sub[side][i]==b.sub[side][i],"delta sub");
  }
 }
}
int main(){
 std::vector<Position> p;std::vector<ThreatState> st;
 for(auto name:{"fuzz-prefix-fens.txt","special-fens.txt"}){
  std::ifstream in(name);ck(bool(in),"file");std::string line;
  while(std::getline(in,line)){Position v;ck(v.set_fen(line),"fen");p.push_back(v);ThreatState s{};threat_state(v,s);st.push_back(s);}
 }
 int trials=0,max_rows=0,overflows=0;
 for(unsigned i=0;i<p.size();++i){test(p[i],nullptr);++trials;for(unsigned lag=0;lag<=12&&lag<=i;++lag){test(p[i],&st[i-lag]);++trials;}
  ThreatDelta d;if(!threat_delta(nullptr,st[i],true,d))++overflows;max_rows=std::max(max_rows,d.n_add);
 }
 std::mt19937 gen(1370);
 for(int i=0;i<20000;++i){test(p[gen()%p.size()],&st[gen()%p.size()]);++trials;}
 std::printf("PASS boards=%zu comparisons=%d max_dual_rows=%d overflow_count=%d\n",p.size(),trials,max_rows,overflows);
}
