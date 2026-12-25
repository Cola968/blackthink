#include "position.hpp"
#include <charconv>
#include <climits>
#include <sstream>
#include <cstring>

namespace bt {
namespace {
const int KN[8][2] = {{1, 2}, {2, 1}, {-1, 2}, {-2, 1}, {1, -2}, {2, -1}, {-1, -2}, {-2, -1}};
const int KG[8][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
const int DIAG[4][2] = {{1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
const int ORTH[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
inline bool ok(int f, int r) { return f >= 0 && f < 8 && r >= 0 && r < 8; }
bool square_attacked(const int* board, int sq, Color by);
const char* PCH = "PNBRQKpnbrqk";
bool parse_counter(const std::string& field, int minimum, int& value) {
  const auto* end = field.data() + field.size();
  const auto result = std::from_chars(field.data(), end, value);
  return result.ec == std::errc{} && result.ptr == end && value >= minimum;
}
// castling rights mask removed when a piece moves from/to a square
int castle_mask(int sq) {
  switch (sq) {
    case 0: return WQ;
    case 4: return WK | WQ;
    case 7: return WK;
    case 56: return BQ;
    case 60: return BK | BQ;
    case 63: return BK;
    default: return 0;
  }
}

// Zobrist keys from a fixed-seed splitmix64 so hashes are reproducible across builds.
struct Zobrist {
  U64 psq[12][64], side, castle[16], ep_file[8];
  Zobrist() {
    U64 s = 0x426C61636B7468ULL;  // "Blackth"
    auto next = [&] {
      U64 z = (s += 0x9E3779B97F4A7C15ULL);
      z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
      z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
      return z ^ (z >> 31);
    };
    for (auto& p : psq) for (auto& k : p) k = next();
    side = next();
    for (auto& k : castle) k = next();
    for (auto& k : ep_file) k = next();
  }
};
const Zobrist Z;
}  // namespace

std::string sq_name(int sq) { return std::string{char('a' + sq % 8), char('1' + sq / 8)}; }

std::string Move::str() const {
  std::string s = sq_name(from()) + sq_name(to());
  if (is_promo()) s += "nbrq"[flags() & 3];
  return s;
}

void Position::put(int p, int sq) {
  board[sq] = p;
  key_ ^= Z.psq[p][sq];
  bb[p] |= 1ULL << sq;
  occ[color_of(p)] |= 1ULL << sq;
}
void Position::remove(int sq) {
  int p = board[sq];
  key_ ^= Z.psq[p][sq];
  bb[p] &= ~(1ULL << sq);
  occ[color_of(p)] &= ~(1ULL << sq);
  board[sq] = NO_PIECE;
}

bool Position::set_fen(const std::string& fen) {
  Position np{Empty{}};
  std::istringstream is(fen);
  std::string pl, stm, cr, eps;
  if (!(is >> pl >> stm >> cr >> eps)) return false;
  int f = 0, r = 7;
  bool previous_digit = false;
  for (char c : pl) {
    if (c == '/') {
      if (f != 8) return false;
      f = 0;
      if (--r < 0) return false;
      previous_digit = false;
    } else if (c >= '1' && c <= '8') {
      if (previous_digit) return false;
      f += c - '0';
      if (f > 8) return false;
      previous_digit = true;
    } else {
      const char* p = std::strchr(PCH, c);
      if (!p || c == '\0' || f > 7) return false;
      np.put(int(p - PCH), r * 8 + f);
      ++f;
      previous_digit = false;
    }
  }
  if (r != 0 || f != 8) return false;
  if (stm == "w") np.side = WHITE; else if (stm == "b") np.side = BLACK; else return false;
  np.castling = 0;
  if (cr != "-")
    for (char c : cr) {
      int right;
      switch (c) {
        case 'K': right = WK; break;
        case 'Q': right = WQ; break;
        case 'k': right = BK; break;
        case 'q': right = BQ; break;
        default: return false;
      }
      if (np.castling & right) return false;
      np.castling |= right;
    }
  np.ep = NO_SQ;
  if (eps != "-") {
    if (eps.size() != 2 || eps[0] < 'a' || eps[0] > 'h' || eps[1] != (np.side == WHITE ? '6' : '3'))
      return false;
    np.ep = (eps[1] - '1') * 8 + (eps[0] - 'a');
    const int push = np.side == WHITE ? -8 : 8;
    if (np.board[np.ep] != NO_PIECE || np.board[np.ep - push] != NO_PIECE ||
        np.board[np.ep + push] != make_piece(~np.side, PAWN))
      return false;
  }
  std::string halfmove, fullmove, extra;
  if (is >> halfmove) {
    if (!(is >> fullmove) || !parse_counter(halfmove, 0, np.halfmove) ||
        !parse_counter(fullmove, 1, np.fullmove) || (is >> extra))
      return false;
  }
  if (__builtin_popcountll(np.bb[make_piece(WHITE, KING)]) != 1 ||
      __builtin_popcountll(np.bb[make_piece(BLACK, KING)]) != 1)
    return false;
  if (np.attacked(np.king_sq(~np.side), np.side)) return false;  // side not to move is in check
  np.key_ = np.compute_key();
  *this = np;
  return true;
}

std::string Position::fen() const {
  std::string s;
  for (int r = 7; r >= 0; --r) {
    int e = 0;
    for (int f = 0; f < 8; ++f) {
      int p = board[r * 8 + f];
      if (p == NO_PIECE) { ++e; continue; }
      if (e) { s += char('0' + e); e = 0; }
      s += PCH[p];
    }
    if (e) s += char('0' + e);
    if (r) s += '/';
  }
  s += side == WHITE ? " w " : " b ";
  if (!castling) s += '-';
  else {
    if (castling & WK) s += 'K';
    if (castling & WQ) s += 'Q';
    if (castling & BK) s += 'k';
    if (castling & BQ) s += 'q';
  }
  s += ' ' + (ep == NO_SQ ? std::string("-") : sq_name(ep));
  s += ' ' + std::to_string(halfmove) + ' ' + std::to_string(fullmove);
  return s;
}

// Repetition distinguishes an en-passant target only when the capture is legal.
bool Position::ep_relevant() const {
  if (ep == NO_SQ) return false;
  const int file = ep % 8;
  const int captured = ep + (side == WHITE ? -8 : 8);
  const int pawn = make_piece(side, PAWN);
  for (int offset : {-1, 1}) {
    if (file + offset < 0 || file + offset >= 8 || board[captured + offset] != pawn) continue;
    int after[64];
    std::memcpy(after, board, sizeof(board));
    after[captured] = after[captured + offset] = NO_PIECE;
    after[ep] = pawn;
    if (!square_attacked(after, king_sq(side), ~side)) return true;
  }
  return false;
}

void Position::toggle_ep_key() {
  if (ep_relevant()) key_ ^= Z.ep_file[ep % 8];
}

U64 Position::compute_key() const {
  U64 k = 0;
  for (int sq = 0; sq < 64; ++sq)
    if (board[sq] != NO_PIECE) k ^= Z.psq[board[sq]][sq];
  if (side == BLACK) k ^= Z.side;
  k ^= Z.castle[castling];
  if (ep_relevant()) k ^= Z.ep_file[ep % 8];
  return k;
}

bool Position::insufficient_material() const {
  for (Color c : {WHITE, BLACK})
    if (bb[make_piece(c, PAWN)] | bb[make_piece(c, ROOK)] | bb[make_piece(c, QUEEN)]) return false;
  int minors = __builtin_popcountll(bb[make_piece(WHITE, KNIGHT)] | bb[make_piece(WHITE, BISHOP)] |
                                    bb[make_piece(BLACK, KNIGHT)] | bb[make_piece(BLACK, BISHOP)]);
  if (minors <= 1) return true;
  // Only bishops (no knights) and all of them on squares of one colour: no mate is possible for either side (dead position).
  if (bb[make_piece(WHITE, KNIGHT)] | bb[make_piece(BLACK, KNIGHT)]) return false;
  const U64 bishops = bb[make_piece(WHITE, BISHOP)] | bb[make_piece(BLACK, BISHOP)];
  constexpr U64 DARK = 0xAA55AA55AA55AA55ULL;
  return (bishops & DARK) == 0 || (bishops & ~DARK) == 0;
}

int Position::king_sq(Color c) const { return __builtin_ctzll(bb[make_piece(c, KING)]); }

namespace {
bool square_attacked(const int* board, int sq, Color by) {
  int f = sq % 8, r = sq / 8;
  // pawns: a pawn of color `by` attacks sq if it stands one rank behind (from its view)
  int pr = by == WHITE ? r - 1 : r + 1;
  for (int df : {-1, 1})
    if (ok(f + df, pr) && board[pr * 8 + f + df] == make_piece(by, PAWN)) return true;
  for (auto& d : KN)
    if (ok(f + d[0], r + d[1]) && board[(r + d[1]) * 8 + f + d[0]] == make_piece(by, KNIGHT)) return true;
  for (auto& d : KG)
    if (ok(f + d[0], r + d[1]) && board[(r + d[1]) * 8 + f + d[0]] == make_piece(by, KING)) return true;
  auto ray = [&](const int (*dirs)[2], PieceType a, PieceType b) {
    for (int i = 0; i < 4; ++i) {
      int x = f + dirs[i][0], y = r + dirs[i][1];
      while (ok(x, y)) {
        int p = board[y * 8 + x];
        if (p != NO_PIECE) {
          if (color_of(p) == by && (type_of(p) == a || type_of(p) == b)) return true;
          break;
        }
        x += dirs[i][0];
        y += dirs[i][1];
      }
    }
    return false;
  };
  return ray(DIAG, BISHOP, QUEEN) || ray(ORTH, ROOK, QUEEN);
}
}  // namespace

namespace {
// Reverse attacks for leapers and one mask per sliding ray. A ray's first
// occupied square is selected by bit scan, not by walking the mailbox.
struct AttackMasks {
  U64 pawn[2][64]{}, knight[64]{}, king[64]{}, ray[8][64]{}, diagonal[64]{}, straight[64]{};
  constexpr AttackMasks() {
    constexpr int dirs[8][2] = {{1,1},{-1,1},{1,-1},{-1,-1},{1,0},{-1,0},{0,1},{0,-1}};
    for (int sq = 0; sq < 64; ++sq) {
      const int f = sq % 8, r = sq / 8;
      for (int t = 0; t < 64; ++t) {
        const int df = t % 8 - f, dr = t / 8 - r;
        const int af = df < 0 ? -df : df, ar = dr < 0 ? -dr : dr;
        const U64 bit = U64(1) << t;
        if (af == 1 && dr == -1) pawn[WHITE][sq] |= bit;
        if (af == 1 && dr == 1) pawn[BLACK][sq] |= bit;
        if ((af == 1 && ar == 2) || (af == 2 && ar == 1)) knight[sq] |= bit;
        if (t != sq && af <= 1 && ar <= 1) king[sq] |= bit;
      }
      for (int d = 0; d < 8; ++d) {
        int x = f + dirs[d][0], y = r + dirs[d][1];
        while (x >= 0 && x < 8 && y >= 0 && y < 8) {
          const U64 b=U64(1)<<(y*8+x);
          ray[d][sq] |= b;
          if(d<4)diagonal[sq]|=b;else straight[sq]|=b;
          x += dirs[d][0]; y += dirs[d][1];
        }
      }
    }
  }
};
constexpr AttackMasks ATTACK_MASKS{};
}  // namespace

bool Position::attacked(int sq, Color by) const {
  if ((ATTACK_MASKS.pawn[by][sq] & pieces(by, PAWN)) ||
      (ATTACK_MASKS.knight[sq] & pieces(by, KNIGHT)) ||
      (ATTACK_MASKS.king[sq] & pieces(by, KING))) return true;
  const U64 occ = occupied();
  const U64 diag = pieces(by, BISHOP) | pieces(by, QUEEN);
  const U64 orth = pieces(by, ROOK) | pieces(by, QUEEN);
  for (int d = 0; d < 8; ++d) {
    const U64 ray = ATTACK_MASKS.ray[d][sq];
    const U64 sliders = d < 4 ? diag : orth;
    if (!(ray & sliders)) continue;
    const U64 blockers = ray & occ;  // nonzero: at least one attacker on ray
    const bool ascending = d == 0 || d == 1 || d == 4 || d == 6;
    const int first = ascending ? __builtin_ctzll(blockers) : 63 - __builtin_clzll(blockers);
    if ((U64(1) << first) & sliders) return true;
  }
  return false;
}

// Compute the attack state after a legal move, without mutating the board,
// hash, counters or history. The opposing king stays on its square.
bool Position::gives_check(Move m) const {
  const Color us=side;
  const int from=m.from(),to=m.to(),fl=m.flags(),ksq=king_sq(~us);
  const PieceType before=type_of(piece_on(from)), after=m.is_promo()?m.promo_type():before;
  const U64 f=U64(1)<<from,t=U64(1)<<to;
  // A non-special move cannot expose a check unless its source lies on a
  // king ray with an own relevant slider, or its destination directly attacks.
  // Position::set_fen rejects an already-checked opponent; legal play preserves this.
  if(fl!=EP_CAPTURE && fl!=KING_CASTLE && fl!=QUEEN_CASTLE){
    const U64 diag=ATTACK_MASKS.diagonal[ksq],orth=ATTACK_MASKS.straight[ksq];
    U64 direct=0;
    switch(after){
      case PAWN:direct=ATTACK_MASKS.pawn[us][ksq];break;
      case KNIGHT:direct=ATTACK_MASKS.knight[ksq];break;
      case BISHOP:direct=diag;break;
      case ROOK:direct=orth;break;
      case QUEEN:direct=diag|orth;break;
      case KING:direct=ATTACK_MASKS.king[ksq];break;
      default:break;
    }
    if(!(direct&t) &&
        !((f&diag)&&(diag&(pieces(us,BISHOP)|pieces(us,QUEEN)))) &&
        !((f&orth)&&(orth&(pieces(us,ROOK)|pieces(us,QUEEN))))) return false;
  }
  U64 occ=(occupied() & ~f)|t;
  if(fl==EP_CAPTURE)occ &= ~(U64(1)<<(to+(us==WHITE?-8:8)));
  U64 pawns=pieces(us,PAWN),knights=pieces(us,KNIGHT),bishops=pieces(us,BISHOP);
  U64 rooks=pieces(us,ROOK),queens=pieces(us,QUEEN),kings=pieces(us,KING);
  auto change=[&](PieceType pt,U64 b){
    if(before==pt)b &= ~f;
    if(after==pt)b |= t;
    return b;
  };
  pawns=change(PAWN,pawns);knights=change(KNIGHT,knights);bishops=change(BISHOP,bishops);
  rooks=change(ROOK,rooks);queens=change(QUEEN,queens);kings=change(KING,kings);
  if(fl==KING_CASTLE){U64 rf=U64(1)<<(to+1),rt=U64(1)<<(to-1);occ=(occ&~rf)|rt;rooks=(rooks&~rf)|rt;}
  else if(fl==QUEEN_CASTLE){U64 rf=U64(1)<<(to-2),rt=U64(1)<<(to+1);occ=(occ&~rf)|rt;rooks=(rooks&~rf)|rt;}
  if((ATTACK_MASKS.pawn[us][ksq]&pawns)||(ATTACK_MASKS.knight[ksq]&knights)||(ATTACK_MASKS.king[ksq]&kings))return true;
  const U64 diag=bishops|queens,orth=rooks|queens;
  for(int d=0;d<8;++d){
    const U64 ray=ATTACK_MASKS.ray[d][ksq],sliders=d<4?diag:orth;
    if(!(ray&sliders))continue;
    const U64 blockers=ray&occ;
    const bool ascending=d==0||d==1||d==4||d==6;
    const int first=ascending?__builtin_ctzll(blockers):63-__builtin_clzll(blockers);
    if((U64(1)<<first)&sliders)return true;
  }
  return false;
}

bool Position::legal_after(Move m) const {
  const Color us = side, by = ~us;
  const int from=m.from(), to=m.to(), fl=m.flags();
  const int king=king_sq(us), sq=(from==king ? to : king);
  U64 occ=occupied();
  const U64 frombit=U64(1)<<from, tobit=U64(1)<<to;
  U64 captured=0;
  if (fl==EP_CAPTURE) captured=U64(1)<<(to+(us==WHITE?-8:8));
  else if (m.is_capture()) captured=tobit;
  occ=(occ & ~(frombit|captured)) | tobit;
  if(fl==KING_CASTLE) occ=(occ & ~(U64(1)<<(to+1))) | (U64(1)<<(to-1));
  if(fl==QUEEN_CASTLE) occ=(occ & ~(U64(1)<<(to-2))) | (U64(1)<<(to+1));
  if ((ATTACK_MASKS.pawn[by][sq] & pieces(by, PAWN) & ~captured) ||
      (ATTACK_MASKS.knight[sq] & pieces(by, KNIGHT) & ~captured) ||
      (ATTACK_MASKS.king[sq] & pieces(by, KING) & ~captured)) return false;
  const U64 diag=(pieces(by,BISHOP)|pieces(by,QUEEN))&~captured;
  const U64 orth=(pieces(by,ROOK)|pieces(by,QUEEN))&~captured;
  for(int d=0;d<8;++d) {
    const U64 ray=ATTACK_MASKS.ray[d][sq], sliders=d<4?diag:orth;
    if(!(ray&sliders)) continue;
    const U64 blockers=ray&occ;
    const bool ascending=d==0||d==1||d==4||d==6;
    int first=ascending?__builtin_ctzll(blockers):63-__builtin_clzll(blockers);
    if((U64(1)<<first)&sliders) return false;
  }
  return true;
}

#if defined(BT_EVASION_PREFILTER) && BT_EVASION_PREFILTER
U64 Position::nonking_evasion_targets(Color c) const {
  const Color by = ~c;
  const int sq = king_sq(c);
  const U64 occ = occupied();
  const U64 leapers = (ATTACK_MASKS.pawn[by][sq] & pieces(by, PAWN)) |
                      (ATTACK_MASKS.knight[sq] & pieces(by, KNIGHT)) |
                      (ATTACK_MASKS.king[sq] & pieces(by, KING));
  // Every leaper check requires a capture of that checker; two such checks
  // cannot be answered by an ordinary nonking move.
  if (leapers & (leapers - 1)) return 0;
  U64 targets = leapers ? leapers : ~U64(0);
  const U64 diag = pieces(by, BISHOP) | pieces(by, QUEEN);
  const U64 orth = pieces(by, ROOK) | pieces(by, QUEEN);
  for (int d = 0; d < 8; ++d) {
    const U64 ray = ATTACK_MASKS.ray[d][sq], sliders = d < 4 ? diag : orth;
    if (!(ray & sliders)) continue;
    const U64 blockers = ray & occ;
    const bool ascending = d == 0 || d == 1 || d == 4 || d == 6;
    const int first = ascending ? __builtin_ctzll(blockers) : 63 - __builtin_clzll(blockers);
    const U64 bit = U64(1) << first;
    if (!(bit & sliders)) continue;
    // Capture the first occupied slider or interpose strictly before it.
    const U64 answers = ray & (ascending ? (bit | (bit - 1)) : ~(bit - 1));
    targets &= answers;
    if (!targets) break;
  }
  // With no actual check, ~0 remains: don't rely on the caller's known_check.
  return targets;
}
#endif

U64 Position::absolute_pins(Color c) const {
  const Color by = ~c;
  const int king = king_sq(c);
  const U64 occ = occupied(), own = occupied(c);
  const U64 diag = pieces(by, BISHOP) | pieces(by, QUEEN);
  const U64 orth = pieces(by, ROOK) | pieces(by, QUEEN);
  U64 pinned = 0;
  for (int d = 0; d < 8; ++d) {
    const U64 ray = ATTACK_MASKS.ray[d][king];
    const U64 sliders = d < 4 ? diag : orth;
    if (!(ray & sliders)) continue;
    U64 blockers = ray & occ;
    const bool ascending = d == 0 || d == 1 || d == 4 || d == 6;
    auto first = [ascending](U64 b) {
      return U64(1) << (ascending ? __builtin_ctzll(b) : 63 - __builtin_clzll(b));
    };
    const U64 near = first(blockers);
    if (!(near & own)) continue;
    blockers ^= near;
    if (blockers && (first(blockers) & sliders)) pinned |= near;
  }
  return pinned;
}

void Position::make(Move m, Undo& u) {
  int from = m.from(), to = m.to(), fl = m.flags();
  u = {.captured = NO_PIECE, .castling = castling, .ep = ep, .halfmove = halfmove, .fullmove = fullmove, .key = key_};
  toggle_ep_key();
  key_ ^= Z.castle[castling];
  int p = board[from];
  Color us = side;
  if (halfmove < INT_MAX) ++halfmove;
  if (type_of(p) == PAWN) halfmove = 0;
  if (fl == EP_CAPTURE) {
    int cs = to + (us == WHITE ? -8 : 8);
    u.captured = board[cs];
    remove(cs);
    halfmove = 0;
  } else if (m.is_capture()) {
    u.captured = board[to];
    remove(to);
    halfmove = 0;
  }
  remove(from);
  put(m.is_promo() ? make_piece(us, m.promo_type()) : p, to);
  if (fl == KING_CASTLE) { int rf = to + 1, rt = to - 1; int rk = board[rf]; remove(rf); put(rk, rt); }
  if (fl == QUEEN_CASTLE) { int rf = to - 2, rt = to + 1; int rk = board[rf]; remove(rf); put(rk, rt); }
  castling &= ~(castle_mask(from) | castle_mask(to));
  ep = fl == DOUBLE_PUSH ? (from + to) / 2 : NO_SQ;
  if (us == BLACK && fullmove < INT_MAX) ++fullmove;
  side = ~us;
  key_ ^= Z.side ^ Z.castle[castling];
  toggle_ep_key();
}

void Position::make_null(Undo& u) {
  u = {.captured = NO_PIECE, .castling = castling, .ep = ep, .halfmove = halfmove, .fullmove = fullmove, .key = key_};
  toggle_ep_key();
  ep = NO_SQ;
  halfmove = 0;
  side = ~side;
  key_ ^= Z.side;
}

void Position::unmake_null(const Undo& u) {
  side = ~side;
  ep = u.ep;
  halfmove = u.halfmove;
  key_ = u.key;
}

void Position::unmake(Move m, const Undo& u) {
  side = ~side;
  Color us = side;
  int from = m.from(), to = m.to(), fl = m.flags();
  castling = u.castling; ep = u.ep; halfmove = u.halfmove; fullmove = u.fullmove;
  if (fl == KING_CASTLE) { int rk = board[to - 1]; remove(to - 1); put(rk, to + 1); }
  if (fl == QUEEN_CASTLE) { int rk = board[to + 1]; remove(to + 1); put(rk, to - 2); }
  int moved = m.is_promo() ? make_piece(us, PAWN) : board[to];
  remove(to);
  put(moved, from);
  if (fl == EP_CAPTURE) put(u.captured, to + (us == WHITE ? -8 : 8));
  else if (m.is_capture()) put(u.captured, to);
  key_ = u.key;
}
}  // namespace bt

