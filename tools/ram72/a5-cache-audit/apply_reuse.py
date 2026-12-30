from pathlib import Path
p=Path('src/nnue.cpp');s=p.read_text()
a='void threat_state(const Position& pos, ThreatState& st) {'
b='''namespace {
// Unlike the PEXT masks, these rays include the board edges.
constexpr auto full_threat_rays() {
  std::array<std::array<U64,64>,2> ray{};
  for (int s=0; s<64; ++s) for (int t=0;t<64;++t) if (s!=t) {
    const int df=(s&7)-(t&7), dr=(s>>3)-(t>>3);
    if (!df || !dr) ray[0][s] |= U64(1)<<t;
    if (df==dr || df==-dr) ray[1][s] |= U64(1)<<t;
  }
  return ray;
}
constexpr auto THREAT_RAYS = full_threat_rays();
}
void threat_state_reuse(const Position& pos, ThreatState& st, const ThreatState* from) {
  if (!from) { threat_state(pos,st); return; }
  const U64 occ = st.occ = pos.occupied(), change = from->occ ^ occ;
  for (int p = 0; p < 2; ++p) st.flip[p] = (p ? 56 : 0) ^ ((pos.king_sq(Color(p)) & 7) >= 4 ? 7 : 0);
  for (U64 b = occ; b; b &= b - 1) {
    const int s = __builtin_ctzll(b), a = pos.piece_on(s), t=a%6;
    st.piece[s] = std::uint8_t(a);
    U64 x;
    switch(t) {
      case PAWN: x = att::T.pawn[a / 6][s]; break;
      case KNIGHT: x = att::T.knight[s]; break;
      case KING: x = att::T.king[s]; break;
      default: {
        const U64 ray = t == BISHOP ? THREAT_RAYS[1][s] : t == ROOK ? THREAT_RAYS[0][s] : THREAT_RAYS[0][s] | THREAT_RAYS[1][s];
        if ((from->occ & (U64(1)<<s)) && from->piece[s] == a && !(change & ray)) {
          st.att[s]=from->att[s]; continue;
        }
        x = t == BISHOP ? att::bishop(s,occ) : t == ROOK ? att::rook(s,occ) : att::bishop(s,occ)|att::rook(s,occ);
      }
    }
    st.att[s] = x & occ;
  }
}

'''+a
assert s.count(a)==1;s=s.replace(a,b);p.write_text(s)
p=Path('src/nnue.hpp');s=p.read_text();a='void threat_state(const Position& pos, ThreatState& st);';assert s.count(a)==1;s=s.replace(a,a+'\nvoid threat_state_reuse(const Position& pos, ThreatState& st, const ThreatState* from);');p.write_text(s)
p=Path('src/evaluator.cpp');s=p.read_text()
a='''      nnue::threat_state(pos, st);
      int i = top_ - 1;
      while (i >= 0 && !thr_[std::size_t(i)].ok) --i;'''
b='''      int i = top_ - 1;
      while (i >= 0 && !thr_[std::size_t(i)].ok) --i;
      static const bool reuse = std::getenv("BT_A5_REUSE") != nullptr;
      if (reuse) nnue::threat_state_reuse(pos, st, i>=0 ? &thr_[std::size_t(i)] : nullptr);
      else nnue::threat_state(pos,st);'''
assert s.count(a)==1;s=s.replace(a,b);s='#include <cstdlib>\n'+s;p.write_text(s)
