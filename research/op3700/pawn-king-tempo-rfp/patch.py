import pathlib,hashlib,shutil
S=pathlib.Path('blackthink-audit/ram72/night/handover-g3/source/blackthink-n7-3c6515c8/src');D=pathlib.Path('blackthink-audit/ram72/endgame/pawn-king-tempo-rfp-20261230/src')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(S/'search.cpp')=='8f05125c664ee637434298465e522b6ab5a864a6e1a69b024f6f2c5cb8a0ec9f'
assert sha(S/'search.hpp')=='a1b2afcaca793fc979b2c3a34c87bea91dcff627e631ef1de1f2a126c3627737'
assert sha(S/'uci.cpp')=='9b7fc61d71bdfd66d890c9ac7463e8c8e205c0947b5e6c80c2bbee6b08a7f53a'
shutil.copytree(S,D)
def edit(n,changes):
 p=D/n;s=p.read_text()
 for a,b in changes:
  assert s.count(a)==1,(n,a,s.count(a));s=s.replace(a,b)
 p.write_text(s)
edit('search.hpp',[('X(TmDiv, 24, 8, 60)','X(PawnKingRfp, 0, 0, 1) X(PawnKingRfpDiag, 0, 0, 1) X(TmDiv, 24, 8, 60)')])
edit('search.cpp',[('#include <cstring>','#include <cstring>\n#include <cstdio>'),
('''        (pos_.has_non_pawn_material(us) || has_legal_move(pos_, 0)))
      return beta + (eval - beta) / 3;''','''        (pos_.has_non_pawn_material(us) || has_legal_move(pos_, 0))) {
      bool king_only = false;
      if ((params.PawnKingRfp || params.PawnKingRfpDiag) && !pos_.has_non_pawn_material(us) && !pos_.has_non_pawn_material(~us)) {
        MoveList legal;
        generate_legal(pos_, legal, 0);
        king_only = legal.n > 0;
        for (Move m : legal)
          if (type_of(pos_.piece_on(m.from())) == PAWN) { king_only = false; break; }
        if (king_only && params.PawnKingRfpDiag) {
          std::string path;
          for (int p = 0; p < ply; ++p) {
            if (p) path += ",";
            path += stack_[p].move == Move() ? "0000" : stack_[p].move.str();
          }
          std::fprintf(stderr, "info string PKRFP %d %d %d %d %d %d %s | %s\\n", ply, depth, beta, eval, beta + (eval-beta)/3, int(!params.PawnKingRfp), pos_.fen().c_str(), path.c_str());
        }
      }
      if (!king_only || !params.PawnKingRfp) return beta + (eval - beta) / 3;
    }''')])
print(sha(D/'search.cpp'),sha(D/'search.hpp'))

