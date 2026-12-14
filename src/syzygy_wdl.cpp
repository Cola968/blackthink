#include "syzygy_wdl.hpp"
#include <atomic>
#include <bit>
#include <mutex>
#include <shared_mutex>
#ifdef BT_USE_FATHOM
#include "tbprobe.h"
#endif

namespace bt::syzygy {
namespace {
#ifdef BT_USE_FATHOM
std::atomic<unsigned> pieces{0};
std::shared_mutex io_mutex;
#endif
}
#ifdef BT_USE_FATHOM
unsigned largest() { return pieces.load(std::memory_order_relaxed); }
#endif
unsigned configure(const std::string& path) {
#ifdef BT_USE_FATHOM
  std::unique_lock lock(io_mutex);
  pieces.store(0, std::memory_order_relaxed);
  const bool disable = path.empty() || path == "<empty>";
  if (tb_init(disable ? "" : path.c_str()) && !disable)
    pieces.store(TB_LARGEST, std::memory_order_relaxed);
#else
  (void)path;
#endif
  return largest();
}
Wdl probe(const Position& p) {
#ifdef BT_USE_FATHOM
  // WDL assumes a freshly reset clock. Refuse nonzero counters or castling.
  // Caller must already check path repetition, legality, and terminal states.
  unsigned max = largest();
  if (!max || p.halfmove != 0 || p.castling != 0 ||
      unsigned(std::popcount(p.occupied())) > max) return Wdl::Unknown;
  std::shared_lock lock(io_mutex);
  if (!largest() || unsigned(std::popcount(p.occupied())) > largest()) return Wdl::Unknown;
  const auto both = [&](PieceType t) { return p.pieces(WHITE,t) | p.pieces(BLACK,t); };
  unsigned result = tb_probe_wdl(p.occupied(WHITE), p.occupied(BLACK),
      both(KING), both(QUEEN), both(ROOK), both(BISHOP), both(KNIGHT), both(PAWN),
      0, 0, p.ep == NO_SQ ? 0u : unsigned(p.ep), p.side == WHITE);
  if (result == TB_WIN) return Wdl::Win;
  if (result == TB_LOSS) return Wdl::Loss;
  if (result == TB_DRAW || result == TB_BLESSED_LOSS || result == TB_CURSED_WIN)
    return Wdl::Draw;
#else
  (void)p;
#endif
  return Wdl::Unknown;
}
}
