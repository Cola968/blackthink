#include "search.hpp"
#include <array>
#include <chrono>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <algorithm>
using namespace bt;
namespace bt { struct SearchTestAccess { static void set(Search&s,const std::shared_ptr<const nnue::Network>&n){s.ev_.set_network(n);} }; }
void profile(Search&s,const std::shared_ptr<const nnue::Network>&n){s.params.pawn_hist=1;s.params.cont_hist=1;s.params.capt_hist=1;s.params.bad_capt_order=2;s.params.iir=1;s.params.tt_eval=2;s.params.razor=1;s.params.lmr_adapt=1;s.params.lmr_hist=1;s.params.hist_prune=1;s.params.fut_lmr=1;s.apply_params();SearchTestAccess::set(s,n);}
int ev(const Position&p,const std::shared_ptr<const nnue::Network>&n){Evaluator e;e.set_network(n);e.reset(p);return e.evaluate(p);}
int main(int argc,char**argv){if(argc!=7)return 2;std::string err;std::array<std::shared_ptr<const nnue::Network>,4> nets;const char*names[]={"gen13","deep80-s1","deep80-s2","deep20-s1"};for(int i=0;i<4;i++){nets[i]=nnue::load_file(argv[i+2],err);if(!nets[i]||nets[i]->hidden!=512||nets[i]->arch!=2||nets[i]->bucket_scheme!=1)throw std::runtime_error(err);}
 // In-memory counterfactual only, never export or use for play: actual deep80-s1 with Gen13 feature weights, and then Gen13 hidden biases too.
 auto bias=std::const_pointer_cast<nnue::Network>(nnue::load_file(argv[3],err));auto outbias=std::const_pointer_cast<nnue::Network>(nnue::load_file(argv[3],err));if(!bias||!outbias)throw std::runtime_error(err);std::memcpy(bias->l0w.get(),nets[0]->l0w.get(),6144*512*2);std::memcpy(outbias->l0w.get(),nets[0]->l0w.get(),6144*512*2);std::memcpy(outbias->l0b.get(),nets[0]->l0b.get(),512*2);
 std::ifstream in(argv[1]);std::ofstream out(argv[6]);out<<"id\tphase\tarm\tmode\tstatic_cp\tbucket\tbias_only_cp\toutput_bias_only_cp\tnodes\tdepth\tsearch_cp\tmove\twall_ms\tclock_ms\n";std::string line;int id=0;
 while(std::getline(in,line)){auto k=line.find('\t');std::string ph=line.substr(0,k),fen=line.substr(k+1);Position p;if(!p.set_fen(fen))throw std::runtime_error("fen");MoveList legal;generate_legal(p,legal);if(!legal.n)throw std::runtime_error("terminal");int b=nnue::output_bucket(p,nets[0]->bucket_scheme);int be=ev(p,bias),oe=ev(p,outbias);
 // Rotate and reverse order across fixtures/modes to reduce measurement drift.
 for(int mode=0;mode<3;mode++)for(int j=0;j<4;j++){int arm=(id+mode+(id%2?3-j:j))%4;auto n=nets[arm];Search s(64);profile(s,n);Limits lim;if(mode==0)lim.nodes=5000;if(mode==1)lim.nodes=100000;if(mode==2){lim.time[0]=lim.time[1]=4000;lim.inc[0]=lim.inc[1]=40;}
  int eval=ev(p,n);auto start=std::chrono::steady_clock::now();auto r=s.run(p,{},lim);double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();if(std::find(legal.begin(),legal.end(),r.best)==legal.end())throw std::runtime_error("illegal");out<<id<<'\t'<<ph<<'\t'<<names[arm]<<'\t'<<mode<<'\t'<<eval<<'\t'<<b<<'\t'<<be<<'\t'<<oe<<'\t'<<r.nodes<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.best.str()<<'\t'<<ms<<'\t'<<(mode==2?4000:0)<<std::endl;
 }++id;std::cout<<"FIXTURE "<<id<<std::endl;}if(id!=24)return 3;return 0;}
