#pragma once
#include <string>
#include "types.hpp"

namespace bt {
struct Undo {
  int captured = NO_PIECE;
  int castling = 0;
  int ep = NO_SQ;
  int halfmove = 0;
  int fullmove = 1;
  U64 key = 0;
};

class Position {
 public:
  static constexpr const char* START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
  Position() { set_fen(START_FEN); }
  struct Empty {};
  explicit Position(Empty) { for (auto& b : board) b = NO_PIECE; }
  bool set_fen(const std::string& fen);  // false on invalid input
  std::string fen() const;

  void make(Move m, Undo& u);
  void unmake(Move m, const Undo& u);
  // "Pass" for null-move pruning: switches the side to move and clears en passant. The
  // reversible-move counter restarts at 0 so repetition scans never cross a null move.
  void make_null(Undo& u);
  void unmake_null(const Undo& u);
  bool has_non_pawn_material(Color c) const {
    return (bb[make_piece(c, KNIGHT)] | bb[make_piece(c, BISHOP)] | bb[make_piece(c, ROOK)] | bb[make_piece(c, QUEEN)]) != 0;
  }

  bool gives_check(Move m) const; // exact, legal move, no board/hash mutation
  bool legal_after(Move m) const;  // test own king safety without modifying board
  bool attacked(int sq, Color by) const;  // is sq attacked by color `by`
  U64 absolute_pins(Color c) const;  // own blockers protecting the king from enemy sliders
#if defined(BT_EVASION_PREFILTER) && BT_EVASION_PREFILTER
  // Necessary (not sufficient) destination mask of every legal nonking, non-EP evasion.
  U64 nonking_evasion_targets(Color c) const;
#endif
  bool in_check() const { return attacked(king_sq(side), ~side); }
  int king_sq(Color c) const;
  U64 key() const { return key_; }
  U64 compute_key() const;           // full recomputation (for verification)
  bool insufficient_material() const;  // K vs K, K+minor vs K

  U64 pieces(Color c, PieceType t) const { return bb[make_piece(c, t)]; }
  U64 occupied() const { return occ[0] | occ[1]; }
  U64 occupied(Color c) const { return occ[c]; }
  int piece_on(int sq) const { return board[sq]; }

  Color side = WHITE;
  int castling = 0;
  int ep = NO_SQ;
  int halfmove = 0;
  int fullmove = 1;

 private:
  void put(int p, int sq);
  void remove(int sq);
  U64 bb[12]{};
  U64 occ[2]{};
  int board[64]{};
  U64 key_ = 0;
  bool ep_relevant() const;
  void toggle_ep_key();
};

std::string sq_name(int sq);
}  // namespace bt

