#include "search.hpp"
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <memory>
#include <random>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace bt;
namespace bt { struct SearchTestAccess {
 static void net(Search& s,const std::shared_ptr<const nnue::Network>& n){s.ev_.set_network(n);}
 static std::uint64_t uses1(const Search &s) {
return s.strong_singular_uses_;
 }
 static std::uint64_t uses2(const Search &s) { return s.strong_singular_on_path_ ? 1 : 0; }
}; }
struct Opening {Position p;std::vector<U64> history;std::string moves;};
static uint64_t seed=202612251428;
static std::vector<Opening> openings(const std::string& path,int count) {
 std::vector<Opening> out;std::ifstream in(path);std::string line;
 while(std::getline(in,line)){Opening op;auto sep=line.find('\t');if(sep==std::string::npos)throw std::runtime_error("opening row");auto fen=line.substr(0,sep);op.moves=line.substr(sep+1);std::istringstream ss(op.moves);std::string u;
 while(ss>>u){Move m=parse_uci_move(op.p,u);if(m==Move())throw std::runtime_error("illegal opening");op.history.push_back(op.p.key());Undo undo;op.p.make(m,undo);}if(op.history.size()!=8||op.p.fen()!=fen)throw std::runtime_error("opening FEN mismatch");out.push_back(op);}
 if((int)out.size()!=count)throw std::runtime_error("opening count");return out;
}
static void setup(Search &s,bool enabled){
  s.params.pawn_hist=1;s.params.cont_hist=1;s.params.capt_hist=1;s.params.bad_capt_order=2;s.params.iir=1;s.params.tt_eval=2;s.params.razor=1;s.params.lmr_adapt=1;s.params.lmr_hist=1;s.params.hist_prune=1;s.params.fut_lmr=1;s.params.singular=1;
  s.params.strong_singular=enabled;
  s.apply_params();
}
static const char* feature(){return "StrongSingular";}
int main(int argc,char**argv){
  if(argc!=9){std::cerr<<"usage: paired prefix pairs nodes maxplies opening.tsv network worker workers\n";return 1;}
  int pairs=std::stoi(argv[2]),budget=std::stoi(argv[3]),maxplies=std::stoi(argv[4]);
  if(pairs<1||budget<100||maxplies<1)return 2;
  std::ofstream games(std::string(argv[1])+".games.tsv"), moves(std::string(argv[1])+".moves.tsv");
  games<<"feature\tseed\tpair\tcandidate_color\topening\topening_fen\tresult_candidate\ttermination\tplies\tcontrol_nodes\tcandidate_nodes\tmax_node_overrun\tcandidate_uses1\tcandidate_uses2\tcontrol_uses1\tcontrol_uses2\n";
  moves<<"pair\tcandidate_color\tply\tfen\tmove\tcandidate\tnodes\tdepth\tscore\n";
  std::string err;auto net=nnue::load_file(argv[6],err);if(!net||net->hidden!=512)throw std::runtime_error("network: "+err);int worker=std::stoi(argv[7]),workers=std::stoi(argv[8]);if(worker<0||worker>=workers||workers<1)throw std::runtime_error("workers");auto ops=openings(argv[5],pairs);
  for(int i=worker;i<pairs;i+=workers)for(int c=0;c<2;++c){
    const Color cand=Color(c);
    // New identical 16 MiB tables per game, no prior match history.
    auto control=std::make_unique<Search>(64), candidate=std::make_unique<Search>(64);
    setup(*control,false);setup(*candidate,true);SearchTestAccess::net(*control,net);SearchTestAccess::net(*candidate,net);
    auto op=ops[i]; auto pos=op.p; auto hist=op.history;
    uint64_t cn=0,tn=0,over=0;int ply=0;
    std::string result="*",reason="cap"; // not adjudicated draw
    while(true){
      MoveList legal;generate_legal(pos,legal);
      if(legal.n==0){if(pos.in_check()){result=pos.side==cand?"0":"1";reason="mate";}else{result="0.5";reason="stalemate";}break;}
      if(pos.insufficient_material()){result="0.5";reason="insufficient";break;}
      if(pos.halfmove>=100){result="0.5";reason="50move";break;}
      int n=std::count(hist.begin(),hist.end(),pos.key());
      if(n>=2){result="0.5";reason="threefold";break;}
      if(ply>=maxplies)break;
      bool is_cand=pos.side==cand;
      Search &s=is_cand?*candidate:*control;
      Limits limits;limits.nodes=budget;
      s.stop=false; auto r=s.run(pos,hist,limits);
      if(std::find(legal.begin(),legal.end(),r.best)==legal.end())throw std::runtime_error("illegal move at "+pos.fen());
      if(r.depth<=0)throw std::runtime_error("uncompleted search");
      if(is_cand)tn+=r.nodes;else cn+=r.nodes;
      if(r.nodes>uint64_t(budget))over=std::max(over,r.nodes-budget);
      moves<<i<<'\t'<<c<<'\t'<<ply<<'\t'<<pos.fen()<<'\t'<<r.best.str()<<'\t'<<is_cand<<'\t'<<r.nodes<<'\t'<<r.depth<<'\t'<<r.score<<'\n';
      hist.push_back(pos.key());Undo u;pos.make(r.best,u);
      if(pos.compute_key()!=pos.key())throw std::runtime_error("game key mismatch");
      ++ply;
    }
    games<<feature()<<'\t'<<seed<<'\t'<<i<<'\t'<<(c==0?"white":"black")<<'\t'<<op.moves<<'\t'<<op.p.fen()<<'\t'<<result<<'\t'<<reason<<'\t'<<ply<<'\t'<<cn<<'\t'<<tn<<'\t'<<over<<'\t'<<SearchTestAccess::uses1(*candidate)<<'\t'<<SearchTestAccess::uses2(*candidate)<<'\t'<<SearchTestAccess::uses1(*control)<<'\t'<<SearchTestAccess::uses2(*control)<<std::endl;
    moves.flush();
    std::cout<<feature()<<" "<<i<<" "<<c<<" result="<<result<<" reason="<<reason<<" nodes="<<cn+tn<<std::endl;
  }
}
