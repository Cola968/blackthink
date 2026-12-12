"""Isolated Windows research builds. Never write into the source or release tree."""
import hashlib, os, sys, io, zipfile
from n5_recovery import root, work, net, out, low, sp, verify
verify()
llvm = work/'llvm-mingw-20261202-ucrt-x86_64/bin'
fathom = out/'Fathom/src'
pr = 'e97d21dba5e7b8a1f2369b736d9d7277821a7fd0'
flags = [llvm/'clang++.exe','-std=c++20','-O3','-DNDEBUG','-march=znver3','-mavx2','-flto','-static','-pthread','-Isrc','-Wl,--stack,33554432','-Wl,--threads=1']
units = 'position movegen eval see tt nnue sha256 evaluator search uci main'.split()
def run(*cmd,**opts):
    sp.run(cmd,check=True,creationflags=low,**opts)

def change(file, old, new):
    p = stage/'src'/file
    s = p.read_text()
    if s.count(old)!=1:
        raise ValueError(old)
    p.write_text(s.replace(old,new))

def extract(name):
    target = stage/name
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(sp.check_output(['git','-c','safe.directory='+root.as_posix(),'-C',root,'show',pr+':'+name]))

def tb():
    rev=sp.check_output(['git','-c','safe.directory='+fathom.parent.as_posix(),'-C',fathom.parent,'rev-parse','HEAD'],text=True).strip()
    if rev!='c9c6fef0dddc05d2e242c183acf5833149ab676d':
        raise ValueError('unexpected Fathom revision')
    for path in ('src/syzygy.cpp','src/syzygy.hpp','src/syzygy_coverage.hpp','tools/test_n4_syzygy_wdl_oracle.py','tests/test_syzygy_gate.cpp'):
        extract(path)
    change('uci.hpp','  int threads_ = 1;', '''  std::string syzygy_path_;
  bool syzygy50_=true;
  int threads_ = 1;''')
    change('uci.cpp','#include "uci.hpp"','#include "uci.hpp"\n#include "syzygy.hpp"')
    change('uci.cpp','    send("uciok");','''    send("option name SyzygyPath type string default <empty>");
    send("option name Syzygy50MoveRule type check default true");
    send("uciok");''')
    change('uci.cpp','  if (name == "OwnBook") {','''  if (name == "SyzygyPath") {
    syzygy_path_.clear();
    if (value.empty() || value=="<empty>") return;
    if (syzygy_configure(value)) { syzygy_path_=value; send("info string SyzygyPath loaded"); }
    else send("info string SyzygyPath unavailable");
  } else if (name == "Syzygy50MoveRule") {
    if (value=="true" || value=="false") syzygy50_=value=="true";
  } else if (name == "OwnBook") {''')
    change('uci.cpp','    std::vector<std::thread> workers;', '''    if (!syzygy_path_.empty() && !lim.mate && !lim.infinite && !lim.ponder && !lim.nodes && lim.searchmoves.empty()) {
      int score=0;
      Move m=syzygy_root(pos,hist,syzygy_path_,score,syzygy50_);
      if (m!=Move()) {
        send("info string Syzygy root hit");
        send("info depth 0 score "+format_score(score)+" tbhits 1 pv "+m.str());
        send("bestmove "+m.str());
        return;
      }
    }
    std::vector<std::thread> workers;''')
    run(llvm/'clang.exe','-O3','-I'+str(fathom),'-c',fathom/'tbprobe.c','-o','tb.o')
    return ['-DBT_WITH_FATHOM','-I'+str(fathom),'src/syzygy.cpp','tb.o']

for arm in sys.argv[1:]:
    features=arm.split('+')
    if any(f not in ('razor','corr_hist','singular','cont_hist','node_tm','probcut','syzygy','control','root_verify') for f in features):
        raise ValueError(arm)
    stage = out/arm
    stage.mkdir(exist_ok=True)
    os.chdir(stage)
    # Recreate the screened variants even after fixes land in the development tree.
    archive = sp.check_output(['git','-c','safe.directory='+root.as_posix(),'-C',root,
                               'archive','--format=zip','07dd945df31f80405b791175ffc148d08ef46021','src'])
    with zipfile.ZipFile(io.BytesIO(archive)) as files:
        files.extractall(stage)
    extra=[]
    if 'syzygy' in features:
        extra=tb()
    for feature in features:
        if feature not in ('control','syzygy','root_verify'):
            change('search.hpp',f'static constexpr int {feature} = 0;',f'static constexpr int {feature} = 1;')
    if 'root_verify' in features:
        change('search.cpp','      if (s > alpha && r > 0 && !stop) {','''      // Confirm a strongly reduced root alternative close to the incumbent.
      // Retain the normal PVS window, stop handling and full depth on a raise.
      const bool close_root = ply == 0 && r >= 2 && s >= alpha - 25 &&
                              std::abs(alpha) < VALUE_MATE_BOUND && std::abs(s) < VALUE_MATE_BOUND;
      if ((s > alpha || close_root) && r > 0 && !stop) {''')
    if 'corr_hist' in features:
        # best_move only records alpha raises. Classify the true best on fail-low too.
        change('search.cpp','  Move tried_caps[32];','  Move searched_best;\n  Move tried_caps[32];')
        change('search.cpp','    if (s > best) {\n      best = s;\n      if (s > alpha) {\n        alpha = s;\n        best_move = m;', '''    if (s > best) {
      best = s;
      searched_best = m;
      if (s > alpha) {
        alpha = s;
        best_move = m;''')
        change('search.cpp','!(best_move.is_capture() || best_move.is_promo())','searched_best != Move() && !searched_best.is_capture() && !searched_best.is_promo()')
    if 'cont_hist' in features:
        change('search.cpp','    ev_.push(pos_, l.m[i]);','''    stack_piece_[ply+1] = pos_.piece_on(l.m[i].from());
    stack_to_[ply+1] = l.m[i].to();
    ev_.push(pos_, l.m[i]);''')
    if 'singular' in features:
        # Skip excluded nodes without alternatives. First searched move must have a full window.
        change('search.cpp','    const int i = lazy ? legal_seen++ : j;','    const int i = legal_seen++;')
        change('search.cpp','    if (has_excl && m == excluded_[ply]) continue;', '    if (has_excl && m == excluded_[ply]) { --legal_seen; continue; }')
        change('search.cpp','if (params.singular && ply > 0','if (params.singular && l.n > 1 && ply > 0')
    print('building',arm,flush=True)
    src = ['src/'+u+'.cpp' for u in units]
    run(*flags,'-fprofile-instr-generate',*src,*extra,'-o','instrument.exe')
    run(stage/'instrument.exe','bench','9',net,env=dict(os.environ,LLVM_PROFILE_FILE='bench.profraw'),stdout=sp.DEVNULL)
    run(llvm/'llvm-profdata.exe','merge','bench.profraw','-o','bench.profdata')
    run(*flags,'-fprofile-instr-use=bench.profdata','-Werror=profile-instr-out-of-date',*src,*extra,'-o','candidate.exe')
    print(arm,hashlib.sha256((stage/'candidate.exe').read_bytes()).hexdigest(),flush=True)
