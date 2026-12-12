from pathlib import Path
import subprocess as sp, os, hashlib
root=Path(__file__).resolve().parents[1]
os.chdir(root)
work=root.parents[1]
bin=work/'llvm-mingw-20261202-ucrt-x86_64/bin'
net=work/'n5-experiments/wdl-ablation/wdl-15.bnn'
assert hashlib.sha256(net.read_bytes()).hexdigest()=='62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19'
out=Path('build/n5')
out.mkdir(parents=True,exist_ok=True)
flags=[bin/'clang++.exe','-std=c++20','-O3','-DNDEBUG','-march=znver3','-mavx2','-flto','-static','-pthread','-Isrc','-Wl,--stack,33554432','-Wl,--threads=1']
src=['src/'+f+'.cpp' for f in 'position movegen eval search see tt uci nnue sha256 evaluator main'.split()]
def run(*cmd,**kw):
    sp.run(cmd,check=True,creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS,**kw)
run(*flags,'-fprofile-instr-generate',*src,'-o',out/'train.exe')
os.environ['LLVM_PROFILE_FILE']=str(out/'train.profraw')
run(out/'train.exe','bench','9',net)
run(bin/'llvm-profdata.exe','merge',out/'train.profraw','-o',out/'n5.profdata')
run(*flags,'-fprofile-instr-use=build/n5/n5.profdata','-Werror=profile-instr-out-of-date',*src,'-o',out/'n5.exe')
run(out/'n5.exe',input=f'uci\nsetoption name Hash value 128\nsetoption name Threads value 1\nsetoption name OwnBook value false\nsetoption name EvalFile value {net}\nisready\nquit\n',text=True)
print(hashlib.sha256((out/'n5.exe').read_bytes()).hexdigest())
