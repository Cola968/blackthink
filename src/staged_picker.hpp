#pragma once
#include <algorithm>
#include "search.hpp"
#include "see.hpp"
namespace bt {
// Staged move picker (opt-in, StagedPicker=1). Works on the already legal list `l` (the generator is eager and fully legal, so no move is
// ever illegal here) and yields every move exactly once: TT/root move, good captures + promotions (MVV-LVA + capture history, SEE
// tested only when the capture is about to be returned), killers, quiets (scored only once the stage is reached), bad captures.
struct StagedPicker {
  const Search& s; MoveList& l; Move first; int ply; int* scores;
  int cur = 0, ce = 0, te = 0, stage = 0, kidx = 0;
  StagedPicker(const Search& se, MoveList& ml, int* sc, Move f, int p) : s(se), l(ml), first(f), ply(p), scores(sc) {}
  void swp(int a, int b) { std::swap(l.m[a], l.m[b]); std::swap(scores[a], scores[b]); }
  int best_in(int lo, int hi) const { int b = lo; for (int j = lo + 1; j < hi; ++j) if (scores[j] > scores[b]) b = j; return b; }
  bool next(Move& out) {
    switch (stage) {
    case 0:
      stage = 1;
      if (!(first == Move())) for (int i = 0; i < l.n; ++i) if (l.m[i] == first) { std::swap(l.m[0], l.m[i]); cur = 1; out = l.m[0]; return true; }
      [[fallthrough]];
    case 1: {
      int a = cur, b = l.n;  // captures and promotions to the front
      while (a < b) {
        if (l.m[a].is_capture() || l.m[a].is_promo()) ++a;
        else { --b; std::swap(l.m[a], l.m[b]); }
      }
      ce = te = a;
      for (int i = cur; i < te; ++i) {
        const Move m = l.m[i];
        int sc;
        if (m.is_capture()) {
          const int victim = m.flags() == EP_CAPTURE ? PAWN : type_of(s.pos_.piece_on(m.to()));
          const int attacker = type_of(s.pos_.piece_on(m.from()));
          sc = (1 << 24) + PIECE_VALUE[victim] * 16 - PIECE_VALUE[attacker] / 16 + (m.is_promo() ? PIECE_VALUE[m.promo_type()] : 0);
          if (s.params.capt_hist) sc += s.capt_hist_[s.pos_.piece_on(m.from())][m.to()][victim] / 8;
        } else sc = (1 << 23) + PIECE_VALUE[m.promo_type()];
        scores[i] = sc;
      }
      stage = 2;
    }
      [[fallthrough]];
    case 2:
      while (cur < ce) {
        const int b = best_in(cur, ce);
        const Move m = l.m[b];
        if (m.is_capture() && !m.is_promo() && !see_ge(s.pos_, m, 0)) {  // park as bad capture in [ce, te)
          --ce; swp(b, ce);
          continue;
        }
        swp(cur, b); out = l.m[cur++]; return true;
      }
      cur = te; stage = 3;
      [[fallthrough]];
    case 3:
      while (kidx < 2) {
        const Move k = s.killers_[ply][kidx++];
        if (k == Move() || k == first) continue;
        for (int i = cur; i < l.n; ++i) if (l.m[i] == k) { swp(cur, i); out = l.m[cur++]; return true; }
      }
      for (int i = cur; i < l.n; ++i) {
        const Move m = l.m[i];
        int sc = s.history_[s.pos_.side][m.from()][m.to()];
        if (s.params.cont_hist) sc += s.cont_score(ply, s.pos_.piece_on(m.from()), m.to());
        if (s.params.threat_ordering && s.threat_to_[ply] >= 0 && s.addresses_threat(m, ply)) sc += 4096;
        scores[i] = sc;
      }
      stage = 4;
      [[fallthrough]];
    case 4:
      if (cur < l.n) { const int b = best_in(cur, l.n); swp(cur, b); out = l.m[cur++]; return true; }
      cur = ce; stage = 5;
      [[fallthrough]];
    case 5:
      if (cur < te) { const int b = best_in(cur, te); swp(cur, b); out = l.m[cur++]; return true; }
      stage = 6;
    }
    return false;
  }
};
}  // namespace bt
