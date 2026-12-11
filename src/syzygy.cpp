#include "syzygy.hpp"
#include "movegen.hpp"
#include <algorithm>
#include <bit>
#include <mutex>
#include <tuple>
#include <filesystem>
#include <fstream>
#include <map>
#include <array>
#ifdef BT_WITH_FATHOM
#include "tbprobe.h"
#endif
namespace bt {
// Structural preflight only: a full integrity guarantee needs trusted SHA256s
// and real probes. Refuse partial material pairs and wrong file signatures.
bool syzygy_files_ok(const std::string& path, std::string& reason) {
  namespace fs = std::filesystem;
  std::map<std::string,unsigned> pieces;
  try {
    if (!fs::is_directory(path)) { reason="not a tablebase directory"; return false; }
    for (const auto& entry : fs::directory_iterator(path)) {
      auto ext=entry.path().extension().string();
      if (ext!=".rtbw" && ext!=".rtbz") continue;
      if (!entry.is_regular_file() || entry.file_size()<16 || entry.file_size()%64!=16) {
        reason="invalid tablebase size: "+entry.path().filename().string(); return false;
      }
      std::ifstream in(entry.path(), std::ios::binary);
      std::array<unsigned char,4> magic{};
      in.read(reinterpret_cast<char*>(magic.data()),magic.size());
      const std::array<unsigned char,4> expected=ext==".rtbw" ?
        std::array<unsigned char,4>{0x71,0xe8,0x23,0x5d} : std::array<unsigned char,4>{0xd7,0x66,0x0c,0xa5};
      if (!in || magic!=expected) { reason="invalid tablebase magic: "+entry.path().filename().string(); return false; }
      pieces[entry.path().stem().string()] |= ext==".rtbw" ? 1u : 2u;
    }
  } catch (const fs::filesystem_error& e) { reason=e.what(); return false; }
  if (pieces.empty()) { reason="no tablebase pairs"; return false; }
  for (const auto& [name,mask]:pieces)
    if (mask!=3) { reason="missing WDL/DTZ pair: "+name; return false; }
  reason.clear(); return true;
}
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
    std::string why;
    if (!syzygy_files_ok(p,why)) return false;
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
                 const std::string& path, int& score, bool rule50) {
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
  std::fill_n(results, TB_MAX_MOVES, TB_RESULT_FAILED);
  unsigned root = tb_probe_root(pos.occupied(WHITE), pos.occupied(BLACK),
      bb(KING), bb(QUEEN), bb(ROOK), bb(BISHOP), bb(KNIGHT), bb(PAWN),
      rule50 ? unsigned(pos.halfmove) : 0u, unsigned(pos.castling),
      pos.ep == NO_SQ ? 0u : unsigned(pos.ep), pos.side == WHITE, results);
  if (root == TB_RESULT_FAILED || root == TB_RESULT_CHECKMATE || root == TB_RESULT_STALEMATE) return {};
  Move best;
  std::tuple<int,int,int> bestRank{-1,-9999,-9999};
  int count=0;
  std::array<bool, 256> seen{};
  if (legal.n > int(seen.size())) return {};
  for (int i=0; i<TB_MAX_MOVES && results[i]!=TB_RESULT_FAILED; ++i) {
    unsigned r=results[i];
    int promo=TB_GET_PROMOTES(r);
    int index=-1;
    for (int j=0; j<legal.n; ++j) {
      Move x=legal.m[j];
      int p=x.is_promo() ? QUEEN-x.promo_type()+1 : 0;
      if (x.from()==int(TB_GET_FROM(r)) && x.to()==int(TB_GET_TO(r)) && p==promo) { index=j; break; }
    }
    if (index<0 || seen[index]) return {}; // require one result per distinct legal move
    seen[index]=true;
    Move m=legal.m[index];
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
    if (repeats>=2) w=TB_DRAW;
    int progress=w>TB_DRAW ? -dtz : w<TB_DRAW ? dtz : 0;
    auto rank=std::tuple{w, -repeats, progress};
    if (rank>bestRank) { bestRank=rank; best=m; }
  }
  if (count!=legal.n || best==Move()) return {};
  int w=std::get<0>(bestRank);
  score=(w==TB_WIN || (!rule50 && w>TB_DRAW))?10000:(w==TB_LOSS || (!rule50 && w<TB_DRAW))?-10000:0;
  return best;
}
#else
bool syzygy_configure(const std::string&) { return false; }
Move syzygy_root(Position, const std::vector<U64>&,const std::string&,int&,bool) { return {}; }
#endif
}
