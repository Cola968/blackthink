#include "movegen.cpp"  // access exact internal pseudo visitor in this test TU
#include <iostream>
#include <cassert>
#include <random>
#include <string>
using namespace bt;
struct Counts {
  std::uint64_t positions=0, checks=0, full=0, tactical=0, exists=0,
     ep=0, ep_legal=0, promo_evasion=0, full_skip=0, tactical_skip=0, exists_skip=0;
} c;
void visit(Position& p) {
  ++c.positions;
  bool in=p.in_check();
  c.checks+=in;
  const auto fen=p.fen(); const U64 key=p.key();
  std::cout << fen << '|' << key << '|' << in;
  for (int known : {-1, int(in), 1}) { // 1 without check must fail safe
    MoveList l,t;
    generate_legal(p,l,known); generate_legal_tactical(p,t,known);
    const bool any=has_legal_move(p,known);
    assert(any==(l.n!=0));
    std::cout<<'|'<<known<<':'<<any<<':';
    for (auto m:l) { assert(p.legal_after(m)); std::cout<<m.v<<','; }
    std::cout<<':';
    for (auto m:t) {assert(p.legal_after(m)); std::cout<<m.v<<',';}
  }
  std::cout<<'\n';
  assert(fen==p.fen() && key==p.key() && key==p.compute_key());
  if (!in) return;
  const int king=p.king_sq(p.side);
#if defined(BT_EVASION_PREFILTER) && BT_EVASION_PREFILTER
  const U64 mask=p.nonking_evasion_targets(p.side);
#endif
  auto inspect = [&](Move m, std::uint64_t& total, std::uint64_t& skip) {
    ++total;
#if defined(BT_EVASION_PREFILTER) && BT_EVASION_PREFILTER
    if (m.from()!=king && m.flags()!=EP_CAPTURE && !(mask & (U64(1)<<m.to()))) {
      assert(!p.legal_after(m)); // independent direct safety reference
      ++skip;
    }
#else
    (void)skip;
#endif
  };
  pseudo<false>(p,[&](Move m){
    inspect(m,c.full,c.full_skip);
    if(m.flags()==EP_CAPTURE){++c.ep;c.ep_legal+=p.legal_after(m);}
    c.promo_evasion += m.is_promo() && p.legal_after(m);
    return false;
  });
  pseudo<true>(p,[&](Move m){inspect(m,c.tactical,c.tactical_skip);return false;});
  pseudo<false>(p,[&](Move m){inspect(m,c.exists,c.exists_skip);return p.legal_after(m);});
}
int main() {
  const char* named[]={
    Position::START_FEN,
    "k7/8/8/3pP3/4K3/8/8/8 w - d6 0 1", // EP captures checking pawn
    "7K/8/8/4k3/3Pp3/8/8/8 b - d3 0 1", // color mirror
    "K6r/3P4/8/8/8/8/8/7k w - - 0 1", // promo block
    "7K/8/8/8/8/8/3p4/k6R b - - 0 1", // color mirror
    "1k2r3/8/8/8/1b6/8/8/R3K1N1 w - - 0 1", // rook+bishop double check
    "r3k1n1/8/8/1B6/8/8/8/1K2R3 b - - 0 1",
    "k7/8/8/8/8/5n2/6P1/4K2R w - - 0 1", // knight checking
    "6k1/8/8/8/1b6/8/2P5/4K2R w - - 0 1", // interposition
    "4k2r/2p5/8/1B6/8/8/8/6K1 b - - 0 1",
    "k3r3/8/8/8/8/8/3R4/4K1N1 w - - 0 1", // rook check and blocking
    "4k1n1/3r4/8/8/8/8/8/K3R3 b - - 0 1",
    "k7/8/8/8/8/3q4/1N6/3K4 w - - 0 1",
    "7k/8/8/8/8/8/6q1/7K w - - 0 1",
    "8/8/8/8/8/5k2/6q1/7K w - - 0 1", // checkmate
    "7k/8/8/8/8/5k2/6q1/7K w - - 0 1" // invalid duplicate king, explicitly not used below
  };
  for(int i=0;i<15;++i){Position p; if(!p.set_fen(named[i])) {std::cerr<<"invalid fixture "<<i<<'\n';return 2;} visit(p);}
  std::mt19937 rng(0xB10425);
  for(int game=0;game<40;++game){
    Position p;
    for(int ply=0;ply<100;++ply){
      visit(p);
      MoveList l; generate_legal(p,l);
      if(!l.n)break;
      Move m=l.m[rng()%l.n]; Undo u; p.make(m,u);
      assert(p.compute_key()==p.key());
    }
  }
  std::cerr<<"positions="<<c.positions<<" checks="<<c.checks
    <<" full_pseudo="<<c.full<<" full_rejected_by_mask="<<c.full_skip
    <<" tactical_pseudo="<<c.tactical<<" tactical_rejected_by_mask="<<c.tactical_skip
    <<" exists_visited="<<c.exists<<" exists_rejected_by_mask="<<c.exists_skip
    <<" ep_incheck="<<c.ep<<" ep_legal="<<c.ep_legal
    <<" promo_legal_evasions="<<c.promo_evasion<<'\n';
}
