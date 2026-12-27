// Bounded search-level parity for synthetic A2/A3 H512 networks.
// Complements, never replaces, the longer NNUE search/accumulator tests.
// No trained weights, games, benchmark or strength claim.
#include <algorithm>
#include <cstdio>
#include <memory>
#include <string>
#include "search.hpp"
#include "nnue_testutil.hpp"

using namespace bt;

static std::shared_ptr<const nnue::Network> make_bucket_net(bool mirror) {
  using namespace nnue;
  testutil::Rng r(mirror ? 91 : 90);
  Network n;
  n.hidden = 512; n.arch = 2; n.mirrored = mirror;
  n.num_features = NUM_FEATURES_KB; n.bucket_scheme = 1;
  n.l0w = aligned_array<std::int16_t>(std::size_t(n.num_features) * n.hidden);
  n.l0b = aligned_array<std::int16_t>(n.hidden);
  n.l1w = aligned_array<std::int16_t>(std::size_t(BUCKETS) * 2 * n.hidden);
  n.l1b = aligned_array<std::int32_t>(BUCKETS);
  for (std::size_t i=0; i<std::size_t(n.num_features)*n.hidden; ++i) n.l0w[i]=std::int16_t(r.range(-40,40));
  for (int i=0; i<n.hidden; ++i) n.l0b[i]=std::int16_t(r.range(-40,40));
  for (int i=0; i<BUCKETS*2*n.hidden; ++i) n.l1w[i]=std::int16_t(r.range(-15,15));
  for (int i=0; i<BUCKETS; ++i) n.l1b[i]=r.range(-500000,500000);
  // Exercise actual format loader, not merely an in-memory object.
  auto image=serialise(n);
  std::string err;
  auto loaded=load_memory(image.data(),image.size(),err);
  if (!loaded) std::fprintf(stderr,"network fixture rejected: %s\n",err.c_str());
  return loaded;
}

static SearchResult run(const Position& p, const std::shared_ptr<const nnue::Network>& net,
                        bool max_profile, bool simd, bool finny, bool& ok, long& mismatches,
                        long& refreshes) {
  nnue::set_simd_enabled(simd);
  Evaluator::set_finny(finny);
  Evaluator::set_verify(true);
  auto s=std::make_unique<Search>(16);
  s->ev_.set_network(net);
  if (max_profile) {
    auto& q=s->params;
    q.pawn_hist=q.cont_hist=q.capt_hist=q.iir=q.razor=q.lmr_adapt=q.lmr_hist=q.hist_prune=q.fut_lmr=1;
    q.bad_capt_order=q.tt_eval=2;
    s->apply_params();
  }
  Limits lim; lim.nodes=3000;
  auto result=s->run(p,{},lim);
  mismatches+=Evaluator::verify_mismatches();
  refreshes+=s->ev_.refreshes();
  Evaluator::set_verify(false);
  Position copy=p;
  MoveList legal;
  generate_legal(copy,legal);
  bool found=false;
  for (Move m:legal) if (m==result.best) found=true;
  ok &= found && result.depth>=1 && result.nodes>0 && s->ev_.depth()==0;
  return result;
}

static bool same(const SearchResult& a,const SearchResult& b) {
  return a.best==b.best && a.score==b.score && a.depth==b.depth && a.nodes==b.nodes && a.pv==b.pv;
}

int main() {
  const char* fens[] = {
    Position::START_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "r3k2r/8/8/8/3pP3/8/8/R3K2R b KQkq e3 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "4k3/P7/8/8/8/8/7p/4K3 w - - 0 1"
  };
  bool ok=true;
  long mismatches=0,refreshes=0;
  int comparisons=0,searches=0;
  for (bool mirror:{false,true}) {
    auto net=make_bucket_net(mirror);
    if (!net) return 1;
    for (bool max_profile:{false,true}) for (const char* fen:fens) {
      Position p;
      if (!p.set_fen(fen)) return 1;
      auto scalar=run(p,net,max_profile,false,false,ok,mismatches,refreshes);
      auto simd=run(p,net,max_profile,true,false,ok,mismatches,refreshes);
      auto finny=run(p,net,max_profile,true,true,ok,mismatches,refreshes);
      searches+=3;comparisons+=2;
      if (!same(scalar,simd)||!same(scalar,finny)) {
        ok=false;
        std::fprintf(stderr,"tree parity failed: mirror=%d MAX=%d FEN=%s\n",mirror,max_profile,fen);
      }
    }
  }
  Evaluator::set_verify(false);
  Evaluator::set_finny(true);
  nnue::set_simd_enabled(true);
  // At least one real king-bucket refresh must have been exercised.
  ok &= mismatches==0 && refreshes>0;
  std::printf("searches=%d parity_comparisons=%d accumulator_mismatches=%ld refreshes=%ld simd_available=%d %s\n",
              searches,comparisons,mismatches,refreshes,nnue::simd_enabled(),ok?"PASS":"FAIL");
  return ok?0:1;
}
