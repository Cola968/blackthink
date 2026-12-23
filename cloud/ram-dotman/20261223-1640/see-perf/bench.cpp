#include "search.hpp"
#include "nnue_testutil.hpp"
#include <chrono>
#include <fstream>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
using namespace bt;
namespace bt { struct SearchTestAccess {
 static uint64_t hits(const Search& s) {
#ifdef REUSE
 return s.see_reuse_hits_;
#else
 return 0;
#endif
 }
}; }
static nnue::Network make_m() {
 using namespace nnue;
 testutil::Rng r(2026122304ULL);Network n;int H=512;
 n.hidden=H;n.arch=2;n.mirrored=true;n.num_features=NUM_FEATURES_KB;n.bucket_scheme=1;
 n.l0w=aligned_array<int16_t>(size_t(NUM_FEATURES_KB)*H);n.l0b=aligned_array<int16_t>(H);
 n.l1w=aligned_array<int16_t>(size_t(BUCKETS)*2*H);n.l1b=aligned_array<int32_t>(BUCKETS);
 for(size_t i=0;i<size_t(NUM_FEATURES_KB)*H;++i)n.l0w[i]=int16_t(r.range(-120,120));
 for(int i=0;i<H;++i)n.l0b[i]=int16_t(r.range(-120,120));
 for(size_t i=0;i<size_t(BUCKETS)*2*H;++i)n.l1w[i]=int16_t(r.range(-90,90));
 for(int i=0;i<BUCKETS;++i)n.l1b[i]=r.range(-3000000,3000000);
 for(auto& b:n.provenance)b=uint8_t(r.next());
 return n;
}
int main(int argc,char**argv){
 if(argc==3&&std::string(argv[1])=="generate"){
   auto n=make_m();auto b=nnue::serialise(n);std::ofstream f(argv[2],std::ios::binary);
   f.write(reinterpret_cast<const char*>(b.data()),b.size());return f?0:1;
 }
 if(argc!=5){std::cerr<<"usage: bench fens budget net_or_classical diag\n";return 2;}
 auto budget=std::stoull(argv[2]);std::shared_ptr<const nnue::Network> net;
 if(std::string(argv[3])!="classical"){std::string err;net=nnue::load_file(argv[3],err);if(!net)throw std::runtime_error(err);}
 std::ifstream in(argv[1]);std::string fen;int idx=0;uint64_t total=0,ns=0,hits=0;
 std::cout<<"position\tnodes\tdepth\tscore\tbest\tpv\tns\thits\n";
 while(std::getline(in,fen)){
   Position p;if(!p.set_fen(fen))throw std::runtime_error("bad FEN");
   auto s=std::make_unique<Search>(16);s->params.bad_capt_order=2;
#ifdef REUSE
   s->params.diag_see_reuse=std::stoi(argv[4]);
#endif
   s->apply_params();s->ev_.set_network(net);Limits lim;lim.nodes=budget;s->stop=false;
   auto t=std::chrono::steady_clock::now();auto r=s->run(p,{},lim);
   uint64_t dt=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-t).count();
   MoveList l;generate_legal(p,l);
   if(std::find(l.begin(),l.end(),r.best)==l.end()||r.depth<1||r.nodes>budget)throw std::runtime_error("search validity");
   auto count=SearchTestAccess::hits(*s);std::string pv;for(auto m:r.pv){if(!pv.empty())pv+=" ";pv+=m.str();}
   std::cout<<idx++<<'\t'<<r.nodes<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.best.str()<<'\t'<<pv<<'\t'<<dt<<'\t'<<count<<'\n';
   total+=r.nodes;ns+=dt;hits+=count;
 }
 std::cerr<<"positions="<<idx<<" nodes="<<total<<" ns="<<ns<<" hits="<<hits<<'\n';
}
