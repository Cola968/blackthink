#include "evaluator.hpp"
#include "position.hpp"
#include "movegen.hpp"
#include <cassert>
#include <cstring>
#include <fstream>
#include <iostream>
#include <random>
#include <stdexcept>
using namespace bt;
namespace n=bt::nnue;
uint64_t digest=1469598103934665603ULL;
void mix(int v){digest^=uint32_t(v);digest*=1099511628211ULL;}
void compare(Evaluator& a,Evaluator& b,const Position& p,int h){
 assert(a.top_matches_refresh(p));assert(b.top_matches_refresh(p));
 for(int s=0;s<2;s++){
  assert(std::memcmp(a.top_acc(s),b.top_acc(s),h*2)==0);
  for(int i=0;i<h;i++)mix(a.top_acc(s)[i]);
 }
 assert(a.evaluate(p)==b.evaluate(p));mix(a.evaluate(p));
}
int main(){
 std::mt19937 rng(25122026);
 for(int mode=0;mode<3;mode++){
  int h=32, nf=mode?6144:768;
  n::Network net; net.hidden=h;net.arch=mode?2:1;net.mirrored=mode==2;net.num_features=nf;
  net.l0w=n::aligned_array<int16_t>(nf*h);net.l0b=n::aligned_array<int16_t>(h);
  net.l1w=n::aligned_array<int16_t>(16*h);net.l1b=n::aligned_array<int32_t>(8);
  for(int i=0;i<nf*h;i++)net.l0w[i]=int(rng()%181)-90;
  for(int i=0;i<h;i++)net.l0b[i]=int(rng()%121)-60;
  for(int i=0;i<16*h;i++)net.l1w[i]=int(rng()%201)-100;
  for(int i=0;i<8;i++)net.l1b[i]=int(rng()%10000)-5000;
  auto bytes=n::serialise(net);std::string err;
  auto full=n::load_memory(bytes.data(),bytes.size(),err);assert(full);assert(n::serialise(*full)==bytes);
  std::string path="synthetic-"+std::to_string(mode)+".bnn";
  {std::ofstream f(path,std::ios::binary);f.write(reinterpret_cast<const char*>(bytes.data()),bytes.size());}
  auto loaded=n::load_file(path,err);assert(loaded);
  {std::ifstream f(path,std::ios::binary);std::vector<uint8_t> disk((std::istreambuf_iterator<char>(f)),{});assert(disk==bytes);}
#if BT_FT_COMPACT_ROWS
  if(mode){
    assert(loaded->ft_stored_rows==(mode==2?5632:5696));
    assert(loaded->ft_remap.size()==size_t(nf));
    int retained=0,invalid=0,bad=-1;
    for(int f=0;f<nf;f++){
      int r=loaded->ft_remap[f];if(r==65535){invalid++;bad=f;continue;}
      assert(r==retained++);assert(std::memcmp(net.l0w.get()+size_t(f)*h,loaded->l0w.get()+size_t(r)*h,h*2)==0);
    }
    assert(retained+invalid==nf);
    bool rejected=false;try{n::serialise(*loaded);}catch(const std::logic_error&){rejected=true;}assert(rejected);
    std::vector<int16_t> acc(h);
    for(bool simd:{false,true}){
      n::set_simd_enabled(simd);
      rejected=false;try{n::refresh(*loaded,acc.data(),&bad,1);}catch(const std::logic_error&){rejected=true;}assert(rejected);
      n::FeatureDelta d;d.n_add=1;d.n_sub=1;d.add[0]=bad;d.sub[0]=bad;
      rejected=false;try{n::update(*loaded,acc.data(),acc.data(),d);}catch(const std::logic_error&){rejected=true;}assert(rejected);
      rejected=false;try{n::add_rows(*loaded,acc.data(),&bad,1,false);}catch(const std::logic_error&){rejected=true;}assert(rejected);
      int out=nf;rejected=false;try{n::refresh(*loaded,acc.data(),&out,1);}catch(const std::logic_error&){rejected=true;}assert(rejected);
    }
    // Even discarded row bytes must pass canonical overflow validation before compaction.
    net.l0w[size_t(bad)*h]=32767;auto invalid_bytes=n::serialise(net);
    assert(!n::load_memory(invalid_bytes.data(),invalid_bytes.size(),err,true));
  } else {assert(loaded->ft_remap.empty());assert(n::serialise(*loaded)==bytes);}
#else
  assert(n::serialise(*loaded)==bytes);
#endif
  const char* fens[]={Position::START_FEN,"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1","r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1","4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1","4k3/8/8/8/3Pp3/8/8/4K3 b - d3 0 1","1r2k3/P7/8/8/8/8/7p/4K1R1 w - - 0 1","1r2k3/P7/8/8/8/8/7p/4K1R1 b - - 0 1","4k3/8/8/8/8/8/8/P3K3 w - - 0 1","4k2p/8/8/8/8/8/8/4K3 b - - 0 1"};
  unsigned moves=0,nulls=0,roots=0,castle=0,ep=0,promo=0;long refreshes=0,hits=0;
  for(bool simd:{false,true})for(bool finny:{false,true}){
    n::set_simd_enabled(simd);Evaluator::set_finny(finny);
    Evaluator a,b;a.set_network(full);b.set_network(loaded);
    for(auto fen:fens){
      Position p;assert(p.set_fen(fen));a.reset(p);b.reset(p);roots++;
      for(int ply=0;ply<12;ply++){
        compare(a,b,p,h);
        if(!p.in_check()){Undo nu;a.push_null();b.push_null();p.make_null(nu);compare(a,b,p,h);p.unmake_null(nu);a.pop();b.pop();nulls++;}
        MoveList ml;generate_legal(p,ml);if(!ml.n)break;
        for(auto m:ml){Undo u;a.push(p,m);b.push(p,m);p.make(m,u);compare(a,b,p,h);
          p.unmake(m,u);a.pop();b.pop();moves++;castle+=m.flags()==KING_CASTLE||m.flags()==QUEEN_CASTLE;ep+=m.flags()==EP_CAPTURE;promo+=m.is_promo();}
        Move m=ml.m[rng()%ml.n];Undo u;a.push(p,m);b.push(p,m);p.make(m,u);
      }
    }
    assert(a.refreshes()==b.refreshes()&&a.finny_hits()==b.finny_hits());refreshes+=a.refreshes();hits+=a.finny_hits();
  }
  std::cout<<"mode="<<mode<<" roots="<<roots<<" moves="<<moves<<" ep="<<ep<<" castle="<<castle<<" promo="<<promo<<" null="<<nulls<<" refresh="<<refreshes<<" finny="<<hits<<" digest="<<digest<<" parity=PASS\n";
 }
}
