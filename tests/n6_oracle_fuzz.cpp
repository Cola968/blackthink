// N6 own audit tool: (A) state fuzz - zobrist key == recomputed key after every make/null/unmake, exact restoration of FEN+key; (B) SEE oracle - see_value
// against an exhaustive, LEGALITY-AWARE capture-sequence minimax on the target square (pins, king safety, promotions, en passant, check evasion
// included). Mismatches are listed (static exchange is allowed to differ only where check evasion matters); exit 1 on any key/state error.
// usage: n6_oracle_fuzz [playouts=400] [seed=1] [max_print=12]
#include <algorithm>
#include <iostream>
#include <random>
#include <map>
#include <string>
#include <vector>
#define private public
#include "position.hpp"
#undef private
#include "movegen.hpp"
#include "see.hpp"
#include "eval.hpp"
using namespace bt;

static std::string uci(Move m) { std::string s; for (int sq : {m.from(), m.to()}) { s += char('a' + sq % 8); s += char('1' + sq / 8); } if (m.is_promo()) s += "nbrq"[m.promo_type() - KNIGHT]; return s; }
static int promo_gain(Move m) { return m.is_promo() ? PIECE_VALUE[m.promo_type()] - PIECE_VALUE[PAWN] : 0; }
static int victim(const Position& p, Move m) {
  if (m.flags() == EP_CAPTURE) return PIECE_VALUE[PAWN];
  const int v = p.piece_on(m.to());
  return v == NO_PIECE ? 0 : PIECE_VALUE[type_of(v)];
}
// best net gain for the side to move from captures on `to` (it may stop at any time)
static int ref_gain(Position& p, int to, int depth) {
  if (depth > 20) return 0;
  MoveList l; generate_legal(p, l);
  int best = 0;
  for (Move m : l) {
    if (!m.is_capture() || m.to() != to) continue;
    Undo u; const int g = victim(p, m) + promo_gain(m);
    p.make(m, u); const int v = g - ref_gain(p, to, depth + 1); p.unmake(m, u);
    best = std::max(best, v);
  }
  return best;
}

int main(int argc, char** argv) {
  const int playouts = argc > 1 ? std::atoi(argv[1]) : 400, seed = argc > 2 ? std::atoi(argv[2]) : 1, max_print = argc > 3 ? std::atoi(argv[3]) : 12;
  std::mt19937_64 rng(seed);
  const char* starts[] = {"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
                         "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1",
                         "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", "4k3/8/8/8/8/8/pR6/1r2K3 w - - 0 1"};
  std::map<std::string, long> cat_sign, cat_val;
  long state_err = 0, sees = 0, exact = 0, sign_diff = 0, val_diff = 0, printed = 0;
  for (int g = 0; g < playouts; ++g) {
    Position p; p.set_fen(starts[g % 6]);
    std::vector<Move> played; std::vector<Undo> undos; const std::string f0 = p.fen(); const U64 k0 = p.key();
    for (int ply = 0; ply < 140; ++ply) {
      MoveList l; generate_legal(p, l);
      if (l.n == 0) break;
      if (p.key() != p.compute_key()) { ++state_err; std::cout << "KEY MISMATCH " << p.fen() << "\n"; break; }
      { Position q; q.set_fen(p.fen()); if (q.key() != p.key() && p.ep == NO_SQ) { ++state_err; std::cout << "FEN ROUNDTRIP KEY " << p.fen() << "\n"; } }
      // null move round trip
      if (!p.in_check()) { Undo nu; const std::string f = p.fen(); const U64 k = p.key(); p.make_null(nu); if (p.key() != p.compute_key()) { ++state_err; std::cout << "NULL KEY " << f << "\n"; } p.unmake_null(nu);
        if (p.fen() != f || p.key() != k) { ++state_err; std::cout << "NULL RESTORE " << f << "\n"; } }
      // SEE oracle on every capture/promo here
      for (Move m : l) {
        if (!m.is_capture() && !m.is_promo()) continue;
        if (m.flags() == KING_CASTLE || m.flags() == QUEEN_CASTLE) continue;
        const std::string f = p.fen(); Undo u; const int g0 = victim(p, m) + promo_gain(m);
        p.make(m, u); const bool chk = p.in_check(); const int ref = g0 - ref_gain(p, m.to(), 0); p.unmake(m, u);
        // classification of a mismatch: static exchange is an approximation where check/legality matters
        std::string cat = chk ? "move-gives-check" : m.is_promo() ? "promotion-root" : m.flags() == EP_CAPTURE ? "en-passant" : (p.in_check() ? "in-check-at-root" : "other");
        const int sv = see_value(p, m); ++sees;
        if (sv == ref) ++exact; else { ++val_diff; ++cat_val[cat]; if ((sv >= 0) != (ref >= 0)) { ++sign_diff; ++cat_sign[cat]; }
          if (printed < max_print && (sv >= 0) != (ref >= 0)) { ++printed; std::cout << "SEE sign mismatch: " << f << " move " << uci(m) << " see=" << sv << " oracle=" << ref << "\n"; } }
      }
      Move m = l.m[rng() % l.n]; Undo u; undos.push_back(Undo()); p.make(m, u); undos.back() = u; played.push_back(m);
    }
    for (int i = int(played.size()) - 1; i >= 0; --i) p.unmake(played[i], undos[i]);
    if (p.fen() != f0 || p.key() != k0) { ++state_err; std::cout << "UNMAKE RESTORE failed for playout " << g << "\n"; }
  }
  for (auto& kv : cat_val) std::cout << "  category " << kv.first << ": value differs " << kv.second << ", sign differs " << cat_sign[kv.first] << "\n";
  std::cout << "state errors " << state_err << "; SEE checked " << sees << ": exact " << exact << ", value differs " << val_diff << " (sign differs " << sign_diff << ")\n";
  return state_err ? 1 : 0;
}
