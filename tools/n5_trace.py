"""Build a diagnostic copy. Trace completed searches of specified root moves and replies."""
from n5_recovery import root, out, net, low, sp, work, verify
from n5_regression_suite import CASES
verify()
cc = work/'llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe'
s = (root/'src/search.cpp').read_text()
assert s.count('    if (ply == 0) root_move_nodes_') == 1
s = '#include <iostream>\n'+s.replace('    if (ply == 0) root_move_nodes_', '''
    if (!stop && ply <= 2)
      std::cout << pos_.key() << " " << ply << " " << m.str() << " " << depth << " " << r << " " << alpha << " " << beta << " " << s << " " << nodes_-nodes_before_move << "\\n";
    if (ply == 0) root_move_nodes_''')
(out/'trace.cpp').write_text(s)
(out/'probe.cpp').write_text(r"""
#include <iostream>
#include "search.hpp"
using namespace bt;
int main(int argc,char **v){
  std::string err;
  auto n=nnue::load_file(v[1],err);
  Position p;
  if(!n || !p.set_fen(v[2])) return 2;
  for(int j=5;j<argc;j++){
    Position child=p;
    std::istringstream path(v[j]);
    std::string move;
    while(path>>move){
      Undo u;
      Move m=parse_uci_move(child,move);
      if(m==Move()) return 3;
      child.make(m,u);
      std::cout<<"key "<<child.key()<<" "<<move<<"\n";
    }
  }
  Search s(128);
  s.ev_.set_network(n);
  if(atoi(v[3])){
    s.params.diag_no_nmp=s.params.diag_no_lmr=1;
    s.params.futility=s.params.see_prune=s.params.rfp_max_depth=0;
  }
  Limits l;
  if(atoi(v[4])<100) l.depth=atoi(v[4]); else l.nodes=atoi(v[4]);
  auto r=s.run(p,{},l);
  std::cout<<"result "<<r.best.str()<<" "<<r.score<<" d"<<r.depth<<" n"<<r.nodes;
  for(auto m:r.pv) std::cout<<" "<<m.str();
  std::cout<<"\n";
}
""".replace('#include <iostream>', '#include <iostream>\n#include <sstream>'))
sp.run([cc,'-std=c++20','-O3','-march=znver3','-static','-pthread','-I'+str(root/'src'),
        '-Wl,--stack,33554432','-Wl,--threads=1',out/'probe.cpp',out/'trace.cpp',
        *[root/'src'/f'{src}.cpp' for src in 'position movegen eval see tt nnue sha256 evaluator'.split()],
        '-o',out/'probe.exe'],check=True,creationflags=low)
for case, paths in zip(CASES,[['f7f5 d4e5','e8g8 d1d2'],['b6a5 c3e4','b6d8 c3e4']]):
    name,fen,_=case
    for budget in (6,1500000,5000000):
        for mode in (0,1):
            log=out/f'{name.split()[0]}-{budget}-{mode}.txt'
            with log.open('w') as f:
                sp.run([out/'probe.exe',net,fen,str(mode),str(budget),*paths],stdout=f,creationflags=low,check=True)
            data=log.read_text().splitlines()
            print(log.stem,data[-1],flush=True)
            for path in paths:
                m,reply=path.split()
                key=next(x.split()[1] for x in data if x.startswith('key ') and x.endswith(' '+m))
                for ply,move in [(0,m),(1,reply)]:
                    rows=[x for x in data if f' {ply} {move} ' in x and (not ply or x.startswith(key+' '))]
                    print(len(rows),rows[-1:] or '-',flush=True)
