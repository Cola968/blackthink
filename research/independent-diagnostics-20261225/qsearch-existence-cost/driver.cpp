#include "search.hpp"
#include <chrono>
#include <ctime>
#include <iostream>
#include <stdexcept>
#include <algorithm>
using namespace bt;
namespace bt { extern thread_local std::uint64_t diag_qnodes,diag_qexists,diag_qtactical,diag_qtactical_positive,diag_qlegal_redundant,diag_qterminal; }
namespace bt { struct SearchTestAccess { static void set(Search&s,const std::shared_ptr<const nnue::Network>&n){s.ev_.set_network(n);} static long refreshes(Search&s){return s.ev_.refreshes();} static long hits(Search&s){return s.ev_.finny_hits();} }; }
#ifdef GUARD_DIAGNOSTIC
namespace bt { extern std::uint64_t guard_push_total,guard_refresh_total; }
#endif
static long long cpu_ns(){timespec t{};if(clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t))throw std::runtime_error("cpu clock");return t.tv_sec*1000000000LL+t.tv_nsec;}
int main(int argc,char**argv){if(argc!=6)return 2;std::string err;auto n=nnue::load_file(argv[1],err);if(!n||n->hidden!=512||n->arch!=2||n->bucket_scheme!=1)throw std::runtime_error(err);Position p;if(!p.set_fen(argv[5]))throw std::runtime_error("fen");MoveList legal;generate_legal(p,legal);if(!legal.n)throw std::runtime_error("terminal");Search s(64);s.params.pawn_hist=1;s.params.cont_hist=1;s.params.capt_hist=1;s.params.bad_capt_order=2;s.params.iir=1;s.params.tt_eval=2;s.params.razor=1;s.params.lmr_adapt=1;s.params.lmr_hist=1;s.params.hist_prune=1;s.params.fut_lmr=1;s.params.singular=1;s.apply_params();SearchTestAccess::set(s,n);Evaluator::set_verify(std::stoi(argv[3])!=0);Limits lim;lim.nodes=std::stoull(argv[2]);Search::InfoFn info; if(std::stoi(argv[4]))info=[](const std::string& l){std::cout<<l<<'\n';};
 auto wall=std::chrono::steady_clock::now();auto t0=cpu_ns();auto r=s.run(p,{},lim,info);auto cpu=cpu_ns()-t0;auto elapsed=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-wall).count();if(std::find(legal.begin(),legal.end(),r.best)==legal.end())throw std::runtime_error("illegal");std::cout<<"RESULT\t"<<r.nodes<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.best.str()<<'\t'<<cpu<<'\t'<<elapsed<<'\t'<<Evaluator::verify_mismatches()<<'\t'<<SearchTestAccess::refreshes(s)<<'\t'<<SearchTestAccess::hits(s);for(auto m:r.pv)std::cout<<'\t'<<m.str();std::cout<<'\n';
#ifdef GUARD_DIAGNOSTIC
 std::cout<<"GUARD\t"<<guard_push_total<<'\t'<<guard_refresh_total<<'\n';
#endif
 std::cout<<"COUNTS\t"<<diag_qnodes<<"\t"<<diag_qexists<<"\t"<<diag_qtactical<<"\t"<<diag_qtactical_positive<<"\t"<<diag_qlegal_redundant<<"\t"<<diag_qterminal<<"\n";
 return 0;
}
