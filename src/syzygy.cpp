#include "syzygy.hpp"
#include "movegen.hpp"
#include <algorithm>
#include <bit>
#include <mutex>
#include <tuple>
#ifdef BT_WITH_FATHOM
#include "tbprobe.h"
#endif
namespace bt {
#ifdef BT_WITH_FATHOM
namespace {
struct State {
  std::mutex mutex;
  std::string path;
  bool ready = false;
  ~State() { if (ready) tb_free(); }
  bool load(const std::string& p) {
    if (p == path && ready) return true;
    if (ready) tb_free();
    ready = false;
    path.clear();
    if (p.empty()) return false;
    if (!tb_init(p.c_str())) return false;
    if (!TB_LARGEST) { tb_free(); return false; }
    path = p;
    ready = true;
    return true;
  }
};
State& state() { static State s; return s; }
}
bool syzygy_configure(const std::string& path) {
  auto& s = state();
  std::lock_guard lock(s.mutex);
  return s.load(path);
}
Move syzygy_root(Position pos, const std::vector<U64>& history,
                 const std::string& path, int& score) {
  if (path.empty() || pos.castling || pos.halfmove >= 100 ||
      std::popcount(pos.occupied()) > 5 || pos.insufficient_material()) return {};
  MoveList legal;
  generate_legal(pos, legal);
  if (!legal.n) return {};
  auto& s = state();
  std::lock_guard lock(s.mutex);
  if (!s.load(path) || std::popcount(pos.occupied()) > int(TB_LARGEST)) return {};
  auto bb = [&](PieceType t) { return pos.pieces(WHITE,t) | pos.pieces(BLACK,t); };
  unsigned results[TB_MAX_MOVES];
  unsigned root = tb_probe_root(pos.occupied(WHITE), pos.occupied(BLACK),
      bb(KING), bb(QUEEN), bb(ROOK), bb(BISHOP), bb(KNIGHT), bb(PAWN),
      unsigned(pos.halfmove), unsigned(pos.castling),
      pos.ep == NO_SQ ? 0u : unsigned(pos.ep), pos.side == WHITE, results);
  if (root == TB_RESULT_FAILED || root == TB_RESULT_CHECKMATE || root == TB_RESULT_STALEMATE) return {};
  Move best;
  std::tuple<int,int,int> bestRank{-1,-9999,-9999};
  int count=0;
  for (int i=0; i<TB_MAX_MOVES && results[i]!=TB_RESULT_FAILED; ++i) {
    unsigned r=results[i];
    int promo=TB_GET_PROMOTES(r);
    Move m;
    for (Move x:legal) {
      int p=x.is_promo() ? QUEEN-x.promo_type()+1 : 0;
      if (x.from()==int(TB_GET_FROM(r)) && x.to()==int(TB_GET_TO(r)) && p==promo) { m=x; break; }
    }
    if (m==Move()) return {}; // reject any encoding mismatch
    ++count;
    int w=TB_GET_WDL(r);
    int dtz=TB_GET_DTZ(r);
    Position child=pos;
    Undo u; child.make(m,u);
    int repeats=0;
    if (child.halfmove) {
      if (child.key()==pos.key()) ++repeats;
      auto n=std::min(history.size(),std::size_t(child.halfmove-1));
      for(std::size_t j=0;j<n;++j) repeats += history[history.size()-1-j]==child.key();
    }
    if (repeats>=2 && w>TB_DRAW) w=TB_DRAW;
    int progress=w>TB_DRAW ? -dtz : w<TB_DRAW ? dtz : 0;
    auto rank=std::tuple{w, -repeats, progress};
    if (rank>bestRank) { bestRank=rank; best=m; }
  }
  if (count!=legal.n || best==Move()) return {};
  int w=std::get<0>(bestRank);
  score=w==TB_WIN?10000:w==TB_LOSS?-10000:0;
  return best;
}
#else
bool syzygy_configure(const std::string&) { return false; }
Move syzygy_root(Position, const std::vector<U64>&,const std::string&,int&) { return {}; }
#endif
}
