#!/bin/bash
# Speed builds of one unchanged source tree: plain, LTO, PGO, PGO+LTO. usage: pgo.sh SCRATCHPAD NET [SOURCE OUT]  (run on an idle machine)
# Checks identical node counts at fixed depth, then measures speed with alternating repeats.
S=$1; NET=$2; SRC=${3:-$S/wt-wide}; O=${4:-$S/speed}; PY=$S/venv/bin/python; T=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p $O
cat > $O/train.py <<'PY'
# profile/measure run: fixed depth on committed openings with the MAX-A2 options; prints "nodes seconds"
import sys, time, chess, chess.engine
engine, net, book, n, depth, skip = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
opts = dict(PawnHist=1, ContHist=1, CaptHist=1, BadCaptOrder=2, IIR=1, TTEval=2, Razor=1, LmrAdapt=1, LmrHist=1, HistPrune=1, FutLmr=1, EvalFile=net, Hash=64)
e = chess.engine.SimpleEngine.popen_uci(engine); e.configure(opts)
lines = [l for l in open(book).read().split('\n') if l and l[0] != '#'][skip:skip + n]
nodes, start = 0, time.time()
for line in lines:
    b = chess.Board()
    for m in line.split():
        b.push_uci(m)
    nodes += e.analyse(b, chess.engine.Limit(depth=depth), game=object())['nodes']
print(nodes, round(time.time() - start, 3)); e.quit()
PY
BOOK=$T/openings/balanced_8ply.txt
build(){ cmake -S $SRC -B $O/$1 -DCMAKE_BUILD_TYPE=Release "${@:2}" >$O/$1.cmake.log 2>&1 && cmake --build $O/$1 --target blackthink -j4 >$O/$1.build.log 2>&1 || echo "BUILD FAIL $1"; }
build plain
build lto -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=ON
for v in pgo pgolto pgolto3; do
  lto=OFF; [ $v = pgo ] || lto=ON; m=; [ $v = pgolto3 ] && m='-march=x86-64-v3 '
  build $v -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=$lto -DCMAKE_CXX_FLAGS="${m}-fprofile-generate"
  $PY $O/train.py $O/$v/blackthink $NET $BOOK 40 13 200 > $O/$v.train.log 2>&1   # training positions: lines 200.. ; measured: lines 0..
  find $O/$v -name '*.o' -delete
  build $v -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=$lto -DCMAKE_CXX_FLAGS="${m}-fprofile-use -fprofile-partial-training -Wno-missing-profile"
done
: > $O/speed.tsv
for rep in 1 2 3 4 5; do for v in plain lto pgo pgolto pgolto3; do echo "$v $rep $($PY $O/train.py $O/$v/blackthink $NET $BOOK 30 13 0)" >> $O/speed.tsv; done; done
$PY - $O/speed.tsv <<'PY'
import sys, statistics as st, collections
d = collections.defaultdict(list); nodes = collections.defaultdict(set)
for line in open(sys.argv[1]):
    v, rep, n, t = line.split(); d[v].append(int(n) / float(t)); nodes[v].add(int(n))
same = len(set.union(*nodes.values())) == 1
print('identical node counts across builds and repeats:', same)
for v, x in d.items():
    print(f'{v}: {st.median(x) / 1e6:.3f} Mnps median of {len(x)} ({st.median(x) / st.median(d["plain"]) - 1:+.1%})')
PY
