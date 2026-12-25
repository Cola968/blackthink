// Exact canonical network-visible path exclusion, native bounded streaming helper.
// No disk writes. Build against pinned MAX-A2 position.cpp/movegen.cpp.
#include "position.hpp"
#include "movegen.hpp"
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
#include <limits>
using namespace bt;
using Key=std::array<uint8_t,25>;
constexpr uint32_t MAX_GAMES=6000, MAX_PLY=300, FIRST_PLY=10;
constexpr size_t MAX_RECORDS=size_t(MAX_GAMES)*(MAX_PLY-FIRST_PLY+1);
void need(bool x,const char* m){if(!x)throw std::runtime_error(m);}
U64 horizontal(U64 b){
 b=((b>>1)&0x5555555555555555ULL)|((b&0x5555555555555555ULL)<<1);
 b=((b>>2)&0x3333333333333333ULL)|((b&0x3333333333333333ULL)<<2);
 return ((b>>4)&0x0f0f0f0f0f0f0f0fULL)|((b&0x0f0f0f0f0f0f0f0fULL)<<4);
}
U64 flip_occ(U64 b,int i){if(i&1)b=horizontal(b);if(i&2)b=__builtin_bswap64(b);return b;}
// Lexicographic first 8 LE bytes of canonical key, as numeric big-endian.
U64 signature(U64 occ){U64 m=~U64(0);for(int i=0;i<4;i++)m=std::min(m,__builtin_bswap64(flip_occ(occ,i)));return m;}
Key oriented(const Position& p,int i){
 Key k{};U64 b=flip_occ(p.occupied(),i);for(int j=0;j<8;j++)k[j]=uint8_t(b>>(j*8));
 int n=0;
 for(;b;b&=b-1){const int sq=__builtin_ctzll(b),old=sq^((i&1)?7:0)^((i&2)?56:0);
  int pc=p.piece_on(old);need(pc>=0&&pc<12&&n<32,"bad piece key");
  if(i&2)pc=(pc+6)%12;
  k[8+n/2]|=uint8_t(pc<<(4*(n%2)));++n;
 }
 k[24]=uint8_t(int(p.side)^((i&2)?1:0));return k;
}
Key canon(const Position& p){Key k=oriented(p,0);for(int i=1;i<4;i++)k=std::min(k,oriented(p,i));return k;}
std::string hex(const Key& k){std::ostringstream o;o<<std::hex<<std::setfill('0');for(auto b:k)o<<std::setw(2)<<unsigned(b);return o.str();}
struct Rec{Key k;uint32_t id;uint16_t ply;};
struct Witness{uint32_t id;uint64_t row;uint16_t hp,cp;Key k;};
static_assert(sizeof(Rec)<=40 && sizeof(Witness)<=64,"memory bound layout");
struct Stats{uint64_t rows=0,plies=0,scope=0,screen=0,hit=0;};
void finish(std::istringstream& ss){std::string x;need(!(ss>>x),"trailing token");}
template<class F> void replay(std::istringstream& ss,uint32_t n,F&& f){
 need(n<=MAX_PLY,"ply cap");Position p;std::string u;
 for(uint32_t ply=1;ply<=n;++ply){
  need(bool(ss>>u)&&u.size()>=4&&u.size()<=5,"missing/long UCI");
  Move m=parse_uci_move(p,u);need(m.v&&m.str()==u,"illegal UCI");
  Undo undo;p.make(m,undo);if(ply>=FIRST_PLY)f(p,ply);
 }finish(ss);
}
int main(int argc,char** argv){
 try{
  std::ios::sync_with_stdio(false);std::cin.tie(nullptr);std::string line;
  if(argc==2&&std::string(argv[1])=="--keys"){
   while(std::getline(std::cin,line)){need(line.size()<=1024,"FEN cap");Position p;need(p.set_fen(line),"bad FEN");auto k=canon(p);
    U64 pre=0;for(int i=0;i<8;i++)pre=(pre<<8)|k[i];need(pre==signature(p.occupied()),"signature mismatch");
    std::cout<<hex(k)<<'\n';}need(std::cin.eof(),"input failure");return 0;
  }
  need(argc==1,"unsupported option");
  std::vector<Rec> a;a.reserve(MAX_RECORDS);
  std::vector<U64> occ;occ.reserve(MAX_RECORDS);
  std::array<bool,MAX_GAMES> blocked{};
  uint32_t nc=0,files=0;bool frozen=false,active=false,done=false;uint64_t cplies=0,totalblocked=0;
  Stats s,total;std::vector<Witness>w;
  while(std::getline(std::cin,line)){need(!done&&line.size()<=8192,"line/after done");std::istringstream in(line);char op;need(bool(in>>op),"empty protocol");
   if(op=='C'){uint32_t id,n;need(!frozen&&bool(in>>id>>n)&&id==nc&&nc<MAX_GAMES,"candidate order/cap");
    replay(in,n,[&](Position& p,uint32_t ply){need(a.size()<MAX_RECORDS,"record cap");auto k=canon(p);auto sig=signature(p.occupied());a.push_back({k,id,uint16_t(ply)});occ.push_back(sig);});
    ++nc;cplies+=n;
   }else if(op=='Z'){uint32_t n;need(!frozen&&bool(in>>n)&&n==nc&&n>0&&!a.empty(),"freeze count");finish(in);
    std::sort(a.begin(),a.end(),[](const Rec& x,const Rec& y){return x.k!=y.k?x.k<y.k:x.id!=y.id?x.id<y.id:x.ply<y.ply;});
    std::sort(occ.begin(),occ.end());occ.erase(std::unique(occ.begin(),occ.end()),occ.end());frozen=true;
    std::cout<<"Z "<<nc<<' '<<cplies<<' '<<a.size()<<' '<<occ.size()<<std::endl;
   }else if(op=='F'){uint32_t id;need(frozen&&!active&&bool(in>>id)&&id==files,"file order");finish(in);active=true;s={};w.clear();
   }else if(op=='H'){uint32_t n;need(active&&bool(in>>n),"historical row sequence");++s.rows;s.plies+=n;
    replay(in,n,[&](Position& p,uint32_t ply){
     ++s.scope;
     if(!std::binary_search(occ.begin(),occ.end(),signature(p.occupied())))return;
     ++s.screen;const auto k=canon(p);
     auto it=std::lower_bound(a.begin(),a.end(),k,[](const Rec& r,const Key& q){return r.k<q;});
     if(it==a.end()||it->k!=k)return;
     ++s.hit;
     for(;it!=a.end()&&it->k==k;++it){if(!blocked[it->id]){blocked[it->id]=true;++totalblocked;w.push_back({it->id,s.rows,uint16_t(ply),it->ply,k});}}
    });
   }else if(op=='E'){uint32_t id;need(active&&bool(in>>id)&&id==files,"file end order");finish(in);active=false;++files;
    total.rows+=s.rows;total.plies+=s.plies;total.scope+=s.scope;total.screen+=s.screen;total.hit+=s.hit;
    std::cout<<"E "<<id<<' '<<s.rows<<' '<<s.plies<<' '<<s.scope<<' '<<s.screen<<' '<<s.hit<<' '<<w.size()<<'\n';
    for(const auto& v:w)std::cout<<"W "<<v.id<<' '<<v.row<<' '<<v.hp<<' '<<v.cp<<' '<<hex(v.k)<<'\n';
    std::cout<<std::flush;
   }else if(op=='D'){need(frozen&&!active&&files>0,"done order");finish(in);done=true;
    std::cout<<"D "<<files<<' '<<total.rows<<' '<<total.plies<<' '<<total.scope<<' '<<total.screen<<' '<<total.hit<<' '<<totalblocked<<std::endl;
   }else throw std::runtime_error("unknown protocol");
  }
  need(done&&std::cin.eof(),"incomplete protocol");return 0;
 }catch(const std::exception& e){std::cerr<<"BLOCK "<<e.what()<<'\n';return 2;}
}
