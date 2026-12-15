#pragma once
#include "kpk.hpp"
namespace bt::kxk {
// Exact WDL and distance in plies to mate for KQK and KRK, without rule 50.
using Result=kpk::Result;
using Pick=kpk::Pick;
using Stats=kpk::Stats;
bool applicable(const Position&);
void initialize();
Result query(int strong_king,int piece,int weak_king,bool strong_turn,PieceType);
Result probe(const Position&);
Pick pick(const Position&,const std::vector<Move>& restricted={});
Stats stats(PieceType);
}
