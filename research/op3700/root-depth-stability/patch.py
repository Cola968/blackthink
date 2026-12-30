import pathlib,hashlib,shutil
S=pathlib.Path('blackthink-audit/ram72/night/handover-g3/source/blackthink-n7-3c6515c8/src');D=pathlib.Path('blackthink-audit/ram72/endgame/root-depth-stability-20261230/src')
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
edit('search.hpp',[('X(TmDiv, 24, 8, 60)','X(RootFullDepth, 0, 0, 1) X(RootDepthDiag, 0, 0, 1) X(TmDiv, 24, 8, 60)')])
edit('search.cpp',[('#include <cstring>','#include <cstring>\n#include <cstdio>'),
('MovePicker mp(*this, ss, tt_move, false, 0, &th);','if (root && params.RootDepthDiag) std::fprintf(stderr, "info string RDS attempt %d %d %d %d\\n", root_depth_, depth, alpha, beta);\n  MovePicker mp(*this, ss, tt_move, false, 0, &th);'),
('int new_depth = depth - 1 + ext, s = 0;','int new_depth = depth - 1 + ext, s = 0;\n    int rds_initial = new_depth;'),
('ss->reduction = new_depth - d;','if (root && params.RootDepthDiag) rds_initial = d;\n      ss->reduction = new_depth - d;'),
('unmake(m, u);\n    if (stop) return 0;\n    if (root) root_nodes_', 'unmake(m, u);\n    if (root && params.RootDepthDiag) std::fprintf(stderr, "info string RDS move %s %d %d %d %d %d %d %d %d\\n", m.str().c_str(), moves, depth, rds_initial, new_depth, s, alpha, beta, int(stop.load()));\n    if (stop) return 0;\n    if (root) root_nodes_'),
('if (depth > 2 && depth < 12 && !is_mate(s)) --depth;  // the remaining moves only need to be shown worse','if (depth > 2 && depth < 12 && !is_mate(s)) {\n          if (root && params.RootDepthDiag) std::fprintf(stderr, "info string RDS shrink %d %d %d\\n", moves, depth, int(!params.RootFullDepth));\n          if (!root || !params.RootFullDepth) --depth;\n        }')])
print(sha(D/'search.cpp'),sha(D/'search.hpp'))

