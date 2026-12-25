#include "search.hpp"
#include <iostream>
#include <stdexcept>
#include <array>
#include <cstdlib>
using namespace bt;
namespace {
int checked=0;
void check(bool b, const char* t) {
  ++checked; if(!b) throw std::runtime_error(t);
}
bool equal(const TTEntry& a,const TTEntry& b){
 return a.key==b.key&&a.move==b.move&&a.score==b.score&&a.depth==b.depth&&a.bound==b.bound&&a.generation==b.generation&&a.halfmove==b.halfmove;
}
std::uint64_t mix(std::uint64_t x) {
 x ^= x >> 30; x *= 0xbf58476d1ce4e5b9ULL; x ^= x >> 27;
 x *= 0x94d049bb133111ebULL; return x ^ (x>>31);
}
}

#ifndef AG03_BASELINE
namespace bt {
struct SearchTestAccess {
 static TTEntry seeded_q(Search& s,const std::shared_ptr<const nnue::Network>& n,bool on, Bound bound, int depth, int score,
                         int clock,int stored_clock,bool oldgen,int& result,std::uint64_t& nodes) {
   Position p; check(p.set_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - "+std::to_string(clock)+" 1"),"FEN");
   s.pos_=p;s.ev_.set_network(n);s.ev_.reset(p);s.keys_={p.key()};s.root_index_=0;s.limits_.infinite=true;s.prepare_clock(false);
   s.params.qtt_keep_deep = on;
   s.tt.clear();
   s.tt.store(p.key(),std::uint8_t(stored_clock),Move(12,28,DOUBLE_PUSH),score,depth,bound);
   if(oldgen) s.tt.new_search();
   result=s.qsearch(-VALUE_INF,VALUE_INF,0);nodes=s.nodes_;
   TTEntry e;check(s.tt.probe(p.key(),std::uint8_t(clock),e),"root TT entry absent");return e;
 }
};
}
#endif
int main(int argc,char** argv){
 try {
   // Actual deterministic TT write/read stream: compile the same stream against
   // unmodified and patched TT; default-OFF digest must exactly match.
   TranspositionTable tt(1); unsigned long long dig=0x9324823ULL;
   for(unsigned i=0;i<8192;++i){
     auto z=mix(i%121+0x831abccULL);
     U64 key=z^((i%3==0)?tt.entries():0);
     std::uint8_t hm=std::uint8_t((i*17)%102);
     if(i%211==0)tt.new_search();
     const Move m((i*7)%64,(i*13)%64,QUIET);
     const int sc=int(i%401)-200;
     const int depth=i%9==0?0:1+int(i%15);
     const auto b=Bound(1+i%3);
     tt.store(key,hm,m,sc,depth,b);
     TTEntry got;const bool hit=tt.probe(key,hm,got);
     check(hit,"current written key missed");
     const std::uint64_t a=got.key^std::uint64_t(got.move)^std::uint64_t(std::uint16_t(got.score))<<16^
      std::uint64_t(std::uint8_t(got.depth))<<32^std::uint64_t(got.bound)<<40^std::uint64_t(got.generation)<<48^std::uint64_t(got.halfmove)<<56;
     dig=mix(dig^a);
   }
   std::cout<<"OFF_stream_digest "<<std::hex<<dig<<std::dec<<" writes 8192\n";
#ifdef AG03_BASELINE
   return 0;
#else
   if(argc!=2) throw std::runtime_error("need exact Gen13 path");
   std::string err; auto n=nnue::load_file(argv[1],err);
   check(bool(n)&&n->hidden==512&&n->arch==2&&n->bucket_scheme==1,"Gen13 network metadata");
   struct Case { Bound oldbound;int depth;int score;int clock;int stored_clock;bool oldgen;bool preserve;const char* description; };
   const std::array<Case,10> cases{{
    {BOUND_LOWER,4,125,0,0,false,true,"min-depth lower"},
    {BOUND_UPPER,9,-125,22,22,false,true,"deep upper"},
    {BOUND_LOWER,3,200,0,0,false,false,"shallow depth3"},
    {BOUND_LOWER,7,125,0,0,true,false,"previous generation"},
    {BOUND_UPPER,7,-90,64,63,false,false,"different halfmove bucket"},
    {BOUND_UPPER,7,-90,63,0,false,true,"existing low-clock alias"},
    {BOUND_LOWER,7,120,99,99,false,true,"same high-clock bucket"},
    {BOUND_LOWER,7,120,99,98,false,false,"different high-clock bucket"},
    {BOUND_UPPER,8,-VALUE_MATE+30,0,0,false,false,"mate bound unchanged"},
    {BOUND_EXACT,8,35,0,0,false,false,"exact old hit unchanged"}
   }};
#ifdef BT_AG03_QTT_DIAG
   tt_qkeep_reset();
#endif
   std::uint64_t retained=0;
   for(auto c:cases){
    Search a(1),b(1);int qa=0,qb=0;std::uint64_t na=0,nb=0;
    auto ea=SearchTestAccess::seeded_q(a,n,false,c.oldbound,c.depth,c.score,c.clock,c.stored_clock,c.oldgen,qa,na);
    auto eb=SearchTestAccess::seeded_q(b,n,true,c.oldbound,c.depth,c.score,c.clock,c.stored_clock,c.oldgen,qb,nb);
    check(qa==qb && na==nb,"same seeded qsearch result and actual nodes");
    if(c.preserve){
      check(ea.depth==0&&ea.bound==BOUND_EXACT,"baseline qsearch did overwrite deep bound");
      check(eb.depth==c.depth && eb.bound==c.oldbound && eb.score==c.score,"candidate retains deep bound");
      ++retained;
    }else{
      check(equal(ea,eb),"unchanged noneligible qsearch write");
    }
    std::cout<<"PASS "<<c.description<<" qscore="<<qa<<" nodes="<<na<<" old_depth="<<c.depth<<" off_depth="<<int(ea.depth)<<" on_depth="<<int(eb.depth)<<"\n";
   }
#ifdef BT_AG03_QTT_DIAG
   check(tt_qkeep_rejections()==retained,"diagnostic rejection count");
   std::cout<<"actual_qsearch_protected_seeded "<<tt_qkeep_rejections()<<"\n";
#endif
   // Normal main-search writes never have the extra flag; collision remains
   // replaceable, different high-clock context is distinct and older generation works.
   tt.clear(); U64 k=0x1234; TTEntry g;
   tt.store(k,0,Move(),88,10,BOUND_LOWER);
   tt.store(k,0,Move(),52,2,BOUND_EXACT,true);
   check(tt.probe(k,0,g)&&g.depth==2,"nonzero depth not protected");
   tt.store(k,0,Move(),88,10,BOUND_UPPER);
   tt.store(k^tt.entries(),0,Move(),52,0,BOUND_EXACT,true);
   check(tt.probe(k^tt.entries(),0,g)&&g.depth==0&&!tt.probe(k,0,g),"collision unchanged");
   std::cout<<"PASS normal main store and collision\n";
   std::cout<<"PASS_TOTAL "<<checked<<" checks; synthetic only; no games/timing/Elo\n";

#endif
 }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
}
