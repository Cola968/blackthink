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
 static std::uint64_t uses1(const Search &s) {
#if defined(FEAT_PAWN)
 return s.pawn_hist_lmr_uses_;
#elif defined(FEAT_CAPTURE)
 return s.capture_lmr_uses_;
#else
 return 0;
#endif
 }
 static std::uint64_t uses2(const Search &s) {
#if defined(FEAT_PAWN)
 return s.pawn_hist_prune_uses_;
#else
 return 0;
#endif
 }
}; }
struct Opening {Position p;std::vector<U64> history;std::string moves;};
static uint64_t seed=20261223;
static std::vector<Opening> openings(int count) {
  std::mt19937_64 rng(seed);
  std::set<U64> seen; std::vector<Opening> out;
  while ((int)out.size()<count) {
    Opening op;
    // 6 plies from standard start, uniformly sampled from sorted legal quiet moves.
    // Avoid selecting from known books or using search/teacher scores.
    for(int j=0;j<6;++j){
      MoveList l;generate_legal(op.p,l);
      std::vector<Move> x;
      for(Move m:l)if(!m.is_capture()&&!m.is_promo())x.push_back(m);
      std::sort(x.begin(),x.end(),[](Move a,Move b){return a.str()<b.str();});
      if(x.empty()) break;
      Move m=x[rng()%x.size()];
      if(!op.moves.empty())op.moves+=" ";
      op.moves+=m.str();op.history.push_back(op.p.key());
      Undo u;op.p.make(m,u);
      if(op.p.compute_key()!=op.p.key())throw std::runtime_error("opening key mismatch");
    }
    if(op.history.size()!=6 || !seen.insert(op.p.key()).second)continue;
    out.push_back(op);
  }
  return out;
}
static void setup(Search &s,bool enabled){
#if defined(FEAT_PAWN)
  s.params.pawn_hist=1;s.params.pawn_hist_weight=4;s.params.lmr_hist=1;s.params.hist_prune=1;
  s.params.pawn_hist_search=enabled;
#elif defined(FEAT_CAPTURE)
  s.params.capt_hist=1;s.params.bad_capt_order=2;s.params.capture_lmr=enabled;
#elif defined(FEAT_ASPIRATION)
  s.params.adaptive_aspiration=enabled;
#elif defined(FEAT_HISTORY)
  s.params.hist_prune=1;s.params.cont_hist=1;s.params.hist_prune_check=enabled;
#else
#error "define feature"
#endif
  s.apply_params();
}
static const char* feature(){
#if defined(FEAT_PAWN)
 return "PawnHistSearch";
#elif defined(FEAT_CAPTURE)
 return "CaptureLMR";
#elif defined(FEAT_ASPIRATION)
 return "AdaptiveAspiration";
#elif defined(FEAT_HISTORY)
 return "HistPruneCheck";
#endif
}
int main(int argc,char**argv){
  if(argc!=5){std::cerr<<"usage: paired prefix pairs nodes maxplies\n";return 1;}
  int pairs=std::stoi(argv[2]),budget=std::stoi(argv[3]),maxplies=std::stoi(argv[4]);
  if(pairs<1||budget<100||maxplies<1)return 2;
  std::ofstream games(std::string(argv[1])+".games.tsv"), moves(std::string(argv[1])+".moves.tsv");
  games<<"feature\tseed\tpair\tcandidate_color\topening\topening_fen\tresult_candidate\ttermination\tplies\tcontrol_nodes\tcandidate_nodes\tmax_node_overrun\tcandidate_uses1\tcandidate_uses2\tcontrol_uses1\tcontrol_uses2\n";
  moves<<"pair\tcandidate_color\tply\tfen\tmove\tcandidate\tnodes\tdepth\tscore\n";
  auto ops=openings(pairs);
  for(int i=0;i<pairs;++i)for(int c=0;c<2;++c){
    const Color cand=Color(c);
    // New identical 16 MiB tables per game, no prior match history.
    auto control=std::make_unique<Search>(16), candidate=std::make_unique<Search>(16);
    setup(*control,false);setup(*candidate,true);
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
