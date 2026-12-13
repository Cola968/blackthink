#include <cstdlib>
#include <array>
#include <thread>
#include <atomic>
#include <exception>
#include <mutex>
#include <vector>
#include <sstream>
#include <algorithm>
#include <cmath>
#include <charconv>
#include <memory>
#include <string_view>
#include "movegen.hpp"
#include "see.hpp"
#include <iostream>
#include "uci.hpp"
#include "soft_label_pilot.hpp"
#include "selected_replay.hpp"

namespace {
// Direct fixed-node labeling: same Search::run and network as UCI;
// explicit history/TT policy and full FEN per row. Output is diagnostic TSV,
// not an approved pack: the block supervisor must check every returned ID.
int label_batch(int argc, char** argv) {
  if (argc != 6) {
    std::cerr << "usage: blackthink label-batch <net> <nodes> <hash-MiB> <fresh|fresh-sparse|retain>\n";
    return 2;
  }
  std::uint64_t nodes = 0, hash = 0;
  auto number = [](std::string_view x, std::uint64_t& v) {
    const auto r = std::from_chars(x.data(), x.data()+x.size(),v);
    return r.ec == std::errc{} && r.ptr == x.data()+x.size();
  };
  const std::string policy = argv[5];
  if (!number(argv[3],nodes) || !nodes || !number(argv[4],hash) || !hash ||
      hash > 4096 || (policy != "fresh" && policy != "fresh-sparse" && policy != "retain")) return 2;
  std::string err;
  auto net = bt::nnue::load_file(argv[2],err);
  if (!net) { std::cerr << err << '\n'; return 2; }
  // Search has large heuristic tables; allocate on heap on Windows.
  auto search = std::make_unique<bt::Search>(static_cast<std::size_t>(hash));
  search->ev_.set_network(net);
  if (policy == "fresh-sparse") search->tt.enable_sparse_clear();
  search->clear(); // match UCI EvalFile load reset
  bt::Limits lim; lim.nodes = nodes;
  std::string line;
  std::uint64_t previous = 0; bool first = true;
  while (std::getline(std::cin,line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    auto sep = line.find('\t');
    std::uint64_t id;
    bt::Position p;
    if (sep == std::string::npos || !number(std::string_view(line).substr(0,sep),id)
        || (!first && id <= previous) || !p.set_fen(line.substr(sep+1))) {
      std::cerr << "invalid or non-increasing job row\n"; return 3;
    }
    first = false; previous = id;
    if (policy != "retain") search->clear();
    search->stop = false;
    auto r = search->run(p,{},lim);
    bt::MoveList legal; bt::generate_legal(p,legal);
    bool found = false;
    for (auto m : legal) if (m == r.best) found = true;
    if (!found || r.depth < 1) {
      std::cerr << "no completed legal result for job " << id << '\n'; return 4;
    }
    std::cout << id << '\t' << bt::format_score(r.score) << '\t' << r.depth
              << '\t' << r.best.str() << '\t' << r.nodes << '\n';
  }
  std::cout.flush();
  return std::cin.bad() || !std::cout ? 5 : 0;
}
// Experimental adaptive labels: no extra search, and no interruption mid-iteration.
// Shadow mode records the first eligible early label but completes the exact 40k
// search. Production early stopping is restricted to explicitly eligible rows.
int label_adaptive(int argc, char** argv) {
  if (argc != 6 && argc != 7) return 2;
  const std::string profile = argc==7 ? argv[6] : "strict";
  if (profile!="strict" && profile!="balanced") return 2;
  const bool balanced = profile=="balanced";
  const int window=balanced?2:3;
  const std::string mode = argv[5];
  if (mode != "shadow" && mode != "early") return 2;
  std::uint64_t nodes = 0, hash = 0;
  auto number = [](std::string_view x, std::uint64_t& v) {
    auto r = std::from_chars(x.data(),x.data()+x.size(),v);
    return r.ec == std::errc{} && r.ptr == x.data()+x.size();
  };
  if (!number(argv[3],nodes) || nodes != 40000 || !number(argv[4],hash) || !hash || hash > 1024) return 2;
  std::string error;
  auto net = bt::nnue::load_file(argv[2],error);
  if (!net) { std::cerr << error << '\n'; return 2; }
  auto search = std::make_unique<bt::Search>(hash);
  search->ev_.set_network(net);
  bt::Limits lim; lim.nodes = nodes;
  std::string line; std::uint64_t previous=0; bool first=true;
  while (std::getline(std::cin,line)) {
    if (!line.empty() && line.back()=='\r') line.pop_back();
    auto a=line.find('\t'), b=a==std::string::npos?a:line.find('\t',a+1);
    std::uint64_t id;
    bt::Position p;
    if (a==std::string::npos || b==std::string::npos ||
        !number(std::string_view(line).substr(0,a),id) || (!first && id<=previous) ||
        !p.set_fen(line.substr(b+1))) return 3;
    auto tier=line.substr(a+1,b-a-1);
    if (tier!="easy" && tier!="hard" && tier!="audit") return 3;
    first=false; previous=id;
    search->clear(); search->stop=false;
    bt::MoveList legal; bt::generate_legal(p,legal);
    // Never use the shortcut for tactical/root checks, forced moves, small
    // endgames, near rule-50 positions, or known difficult training categories.
    bool eligible=tier!="hard" && !p.in_check() && legal.n>=3 &&
                  __builtin_popcountll(p.occupied())>8 && p.halfmove<64;
    struct Sample { bt::Move best; int score=0,depth=0; bool fail=false; };
    std::array<Sample,3> history{};
    int iterations=0;
    bt::SearchResult early;
    bt::Search::IterationFn observer;
    if (eligible) observer=[&](const bt::SearchResult& r,std::uint64_t n,bool fail_low) {
      if (early.depth) return false;
      history[iterations%window]={r.best,r.score,r.depth,fail_low}; ++iterations;
      if (iterations<window || n<(balanced?4000:6000) || n>(balanced?16000:20000) ||
          r.depth<(balanced?6:8) || std::abs(r.score)>(balanced?900:700) ||
          r.best.is_promo() || r.best==bt::Move() ||
          (r.best.is_capture() && (!balanced || !bt::see_ge(p,r.best,0)))) return false;
      int low=r.score, high=r.score;
      for (int j=0;j<window;++j) {
        const auto& h=history[j];
        if (h.best!=r.best || h.fail || h.depth<r.depth-window+1 || std::abs(h.score)>=bt::VALUE_MATE_BOUND) return false;
        low=std::min(low,h.score); high=std::max(high,h.score);
      }
      if (high-low>(balanced?50:30)) return false;
      bt::Position next=p; bt::Undo u; next.make(r.best,u);
      if (next.in_check()) return false;
      early.best=r.best; early.score=r.score; early.depth=r.depth; early.nodes=n;
      return mode=="early" && tier=="easy";
    };
    auto r=search->run(p,{},lim,{},false,observer);
    bool found=false; for(auto m:legal) if(m==r.best) found=true;
    if(!found || r.depth<1) return 4;
    std::cout << id << '\t' << bt::format_score(r.score) << '\t' << r.depth << '\t' << r.best.str()
              << '\t' << r.nodes << '\t' << tier << '\t';
    if(early.depth) std::cout << bt::format_score(early.score) << '\t' << early.depth << '\t'
                             << early.best.str() << '\t' << early.nodes;
    else std::cout << "-\t0\t-\t0";
    std::cout << '\n';
  }
  std::cout.flush(); return std::cin.bad() || !std::cout ? 5 : 0;
}
// Finite, bounded block of independent FENs. Load immutable network once;
// every worker has its own search, evaluator stack, histories and TT.
// Input order is preserved regardless of worker scheduling.
int label_parallel(int argc, char** argv) {
  if(argc!=7) return 2;
  const std::string policy=argv[5];
  if(policy!="fresh" && policy!="fresh-sparse") return 2;
  auto number=[](std::string_view x,std::uint64_t& v){
    const auto r=std::from_chars(x.data(),x.data()+x.size(),v);
    return r.ec==std::errc{} && r.ptr==x.data()+x.size();
  };
  std::uint64_t nodes=0,hash=0,workers=0;
  if(!number(argv[3],nodes)||!nodes||!number(argv[4],hash)||!hash||
     !number(argv[6],workers)||!workers||workers>16||hash>1024||hash*workers>4096) return 2;
  std::string err; auto net=bt::nnue::load_file(argv[2],err);
  if(!net){std::cerr<<err<<'\n';return 2;}
  struct Job {std::uint64_t id;bt::Position p;};
  std::vector<Job> jobs;
  std::string line;std::uint64_t previous=0;bool first=true;
  while(std::getline(std::cin,line)){
    if(!line.empty()&&line.back()=='\r')line.pop_back();
    auto sep=line.find('\t');std::uint64_t id;bt::Position p;
    if(jobs.size()>=10000||sep==std::string::npos||
       !number(std::string_view(line).substr(0,sep),id)||(!first&&id<=previous)||
       !p.set_fen(line.substr(sep+1))) return 3;
    first=false;previous=id;jobs.push_back({id,p});
  }
  if(std::cin.bad()||jobs.empty())return 3;
  std::vector<std::string> results(jobs.size());
  std::atomic<std::size_t> next{0};std::atomic<bool> failed{false};
  std::mutex err_mtx;std::string worker_error;
  auto run=[&]{
    try{
      auto search=std::make_unique<bt::Search>(hash);
      search->ev_.set_network(net);
      if(policy=="fresh-sparse")search->tt.enable_sparse_clear();
      bt::Limits lim;lim.nodes=nodes;
      while(!failed.load(std::memory_order_relaxed)){
        const auto i=next.fetch_add(1,std::memory_order_relaxed);
        if(i>=jobs.size())break;
        const auto& job=jobs[i]; auto p=job.p;
        search->clear();search->stop=false;
        auto r=search->run(p,{},lim);
        bt::MoveList legal;bt::generate_legal(p,legal);
        bool found=false;for(auto m:legal)if(m==r.best)found=true;
        if(!found||r.depth<1)throw std::runtime_error("no completed legal result for job "+std::to_string(job.id));
        results[i]=std::to_string(job.id)+'\t'+bt::format_score(r.score)+'\t'+
                   std::to_string(r.depth)+'\t'+r.best.str()+'\t'+std::to_string(r.nodes)+'\n';
      }
    }catch(const std::exception& e){
      std::lock_guard<std::mutex> lock(err_mtx);worker_error=e.what();failed=true;
    }catch(...){failed=true;}
  };
  // jthread joins even when creating a later thread throws.
  try{
    std::vector<std::jthread> pool;
    const auto count=std::min<std::size_t>(workers,jobs.size());
    for(std::size_t i=0;i<count;++i)pool.emplace_back(run);
  }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 4;}
  if(failed){std::cerr<<worker_error<<'\n';return 4;}
  for(const auto& r:results){if(r.empty())return 4;std::cout<<r;}
  std::cout.flush();return std::cout?0:5;
}
} // namespace

int main(int argc, char** argv) {
  std::ios::sync_with_stdio(false);
  if (argc > 1 && std::string(argv[1]) == "label-selected") return bt::selected_replay::run(argc,argv);
  if (argc > 1 && std::string(argv[1]) == "label-soft-pilot") return bt::soft_pilot::run(argc,argv);
  if (argc > 1 && std::string(argv[1]) == "label-parallel") return label_parallel(argc,argv);
  if (argc > 1 && std::string(argv[1]) == "label-adaptive") return label_adaptive(argc,argv);
  if (argc > 1 && std::string(argv[1]) == "label-batch") return label_batch(argc,argv);
  if (argc > 1 && std::string(argv[1]) == "bench") {
    std::shared_ptr<const bt::nnue::Network> net;
    if (argc > 3) {  // bench <depth> <network file>: same positions with the NNUE evaluation
      std::string err;
      net = bt::nnue::load_file(argv[3], err);
      if (!net) { std::cerr << err << '\n'; return 1; }
    }
    if (argc > 4 && std::string(argv[4]) == "scalar") bt::nnue::set_simd_enabled(false);  // reference kernels
    bt::bench(std::cout, argc > 2 ? std::atoi(argv[2]) : 5, net);
    return 0;
  }
  bt::Uci uci(std::cout);
  uci.loop(std::cin);
  return 0;
}
