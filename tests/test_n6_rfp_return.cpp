#include <sstream>  // include standard classes before the local private-access test seam
#define private public
#include "search.hpp"
#undef private
#include <cstdio>
#include <memory>
using namespace bt;

struct Result { int score; std::uint64_t nodes; };
static Result probe(const char* fen, int beta, bool damp) {
  Position p;
  if (!p.set_fen(fen)) return {VALUE_INF, 0};
  auto s = std::make_unique<Search>(8);
  s->params.rfp_return_damp = damp;
  s->pos_ = p;
  s->ev_.reset(p);
  s->keys_ = {p.key() ^ 1ULL, p.key()};
  s->root_index_ = 0;
  s->limits_.infinite = true;
  s->prepare_clock(false);
  return {s->negamax(1, beta - 1, beta, 1), s->nodes_};
}

int main() {
  const char* won = "7k/8/8/8/8/8/2Q5/K7 w - - 0 1";
  auto raw = probe(won, 1, false);
  auto damp = probe(won, 1, true);
  if (raw.nodes != 1 || damp.nodes != 1 || raw.score <= 1 ||
      damp.score != 1 + (raw.score - 1) / 2) {
    std::printf("FAIL cutoff: raw=%d damp=%d nodes=%llu/%llu\n", raw.score, damp.score,
                (unsigned long long)raw.nodes, (unsigned long long)damp.nodes);
    return 1;
  }
  const char* stalemate = "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1";
  if (probe(stalemate, -10000, false).score != 0 || probe(stalemate, -10000, true).score != 0)
    return 2;
  const char* near50 = "7k/8/8/8/8/8/2Q5/K7 w - - 99 1";
  auto a = probe(near50, 1, false), b = probe(near50, 1, true);
  if (a.score != b.score || a.nodes != b.nodes) return 3;
  std::printf("ok RFP bound remains >= beta (%d -> %d), stalemate and rule-50 guards preserved\n",
              raw.score, damp.score);
  return 0;
}
