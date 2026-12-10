// Own minimal KQK example: a low-clock mate cached at the identical board
// must not survive into the high-clock search. No third-party engine/data.
#include "search.hpp"
#include <iostream>
using namespace bt;

int main() {
  Position low, high, child;
  if (!low.set_fen("k7/3Q4/2K5/8/8/8/8/8 b - - 0 1") ||
      !high.set_fen("k7/4Q3/2K5/8/8/8/8/8 w - - 98 1")) return 1;
  child=high;
  Move forced=parse_uci_move(high,"e7d7");
  if (forced==Move()) return 2;
  Undo u; child.make(forced,u);
  if (child.halfmove!=99 || child.key()!=low.key()) return 3;
  // Black has exactly one legal move, which advances the clock to 100.
  MoveList replies; generate_legal(child,replies);
  if (replies.n!=1 || replies.m[0].str()!="a8b8") return 4;
  child.make(replies.m[0],u);
  if (child.halfmove!=100 || child.in_check()) return 5;

  for (int policy : {0,1,2}) {
    Search warm,cold; warm.params.tt_clock=cold.params.tt_clock=policy;
    Limits l; l.depth=4;
    auto first=warm.run(low,{},l);
    if (first.score > -VALUE_MATE_BOUND) return 6;
    l.depth=1; l.searchmoves={forced};
    auto a=warm.run(high,{},l); auto b=cold.run(high,{},l);
    std::cout<<"TTClock="<<policy<<" low "<<format_score(first.score)
             <<" warm "<<format_score(a.score)<<" cold "<<format_score(b.score)<<"\n";
    if (policy==0 && (a.score<VALUE_MATE_BOUND || b.score>=VALUE_MATE_BOUND)) return 7;
    if (policy!=0 && (a.score!=b.score || a.score>=VALUE_MATE_BOUND)) return 8;
    l.depth=2;
    Search fresh; fresh.params.tt_clock=policy;
    if (fresh.run(high,{},l).score!=0) return 9;
    // Rule50 must not override checkmate at the 100th halfmove.
    Position mate;
    if (!mate.set_fen("k7/1Q6/2K5/8/8/8/8/8 b - - 100 1")) return 10;
    MoveList ml; generate_legal(mate,ml);
    if (ml.n!=0 || !mate.in_check()) return 11;
    Position mating;
    if (!mating.set_fen("k7/3Q4/2K5/8/8/8/8/8 w - - 99 1")) return 13;
    Limits mate_limit; mate_limit.depth=1;
    mate_limit.searchmoves={parse_uci_move(mating,"d7b7")};
    Search mate_search; mate_search.params.tt_clock=policy;
    if (mate_search.run(mating,{},mate_limit).score!=VALUE_MATE-1) return 14;
  }
  // Switching policy in an existing Search instance must discard old entries.
  Search switched; Limits l;l.depth=4;
  switched.run(low,{},l);
  switched.params.tt_clock=1;
  l.depth=1;l.searchmoves={forced};
  if (switched.run(high,{},l).score>=VALUE_MATE_BOUND) return 12;
  std::cout<<"TT clock regression passed\n";
}
