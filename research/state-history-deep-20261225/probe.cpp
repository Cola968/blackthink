#include "search.hpp"
#include <algorithm>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace bt;
namespace bt { struct SearchTestAccess { static void set(Search&s,const std::shared_ptr<const nnue::Network>&n){s.ev_.set_network(n);} }; }
std::vector<std::string> split(std::string l){std::vector<std::string>a;std::stringstream ss(l);std::string t;while(std::getline(ss,t,'\t'))a.push_back(t);return a;}
void setup(Search&s){s.params.pawn_hist=1;s.params.cont_hist=1;s.params.capt_hist=1;s.params.bad_capt_order=2;s.params.iir=1;s.params.tt_eval=2;s.params.razor=1;s.params.lmr_adapt=1;s.params.lmr_hist=1;s.params.hist_prune=1;s.params.fut_lmr=1;s.apply_params();}
int main(int argc,char**argv){
 if(argc!=2)return 2;std::string err;auto net=nnue::load_file(argv[1],err);if(!net||net->hidden!=512||net->arch!=2||net->bucket_scheme!=1)throw std::runtime_error(err);
 std::ifstream in("PANEL.tsv");std::ofstream o("RAW.tsv");o<<"id\tbudget\tfresh_tt_mb\tnodes\tdepth\tscore\tbestmove\tlegal_moves\n";
 std::string l;int count=0;
 while(std::getline(in,l)){
  auto f=split(l);if(f.size()!=4||std::stoi(f[0])!=count)throw std::runtime_error("row");
  Position p;std::vector<U64>hist;std::istringstream ss(f[3]);std::string mv;
  while(ss>>mv){auto m=parse_uci_move(p,mv);if(m==Move())throw std::runtime_error("unreplayable");hist.push_back(p.key());Undo u;p.make(m,u);if(p.key()!=p.compute_key())throw std::runtime_error("key");}
  if(p.fen()!=f[1])throw std::runtime_error("replay FEN mismatch: "+p.fen()+" != "+f[1]);
  Position recon;if(!recon.set_fen(f[2]))throw std::runtime_error("reconstruction");
  for(int budget:{80000,160000}){
   Position q=p;MoveList legal;generate_legal(q,legal);if(!legal.n)throw std::runtime_error("terminal selected");
   std::vector<std::string> names;for(auto m:legal)names.push_back(m.str());std::sort(names.begin(),names.end());
   Search s(2);setup(s);SearchTestAccess::set(s,net);Limits lim;lim.nodes=budget;
   auto r=s.run(q,hist,lim);
   if(r.nodes>uint64_t(budget)||r.nodes==0||r.depth<=0||std::find(legal.begin(),legal.end(),r.best)==legal.end())throw std::runtime_error("budget or legal result");
   o<<count<<'\t'<<budget<<"\t2\t"<<r.nodes<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.best.str()<<'\t';
   bool first=true;for(auto&m:names){if(!first)o<<',';first=false;o<<m;}o<<'\n';
  }
  ++count;o.flush();if(count%24==0)std::cout<<count<<std::endl;
 }
}
