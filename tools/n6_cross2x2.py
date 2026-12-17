#!/usr/bin/env python3
"""2x2 cross test: search {old,new} x NNUE {old,new}. Arms: OO (baseline), NO (new search/old net), ON (old search/new net), NN.
Matches (all paired-opening SPRT via tools/sprt.py, same openings, same budget): NO-OO, ON-OO, NN-OO, NN-NO, NN-ON.
Interaction = elo(NN-OO) - elo(NO-OO) - elo(ON-OO) (descriptive only; no claim from a single run).
Old search = RC1 exe with default options; new search = same exe + --new-search-opt KEY=VAL (default-off candidate options) or a different exe.
Test games only; positions/openings come from the opening file, never from training data. Honours PAUSE-owner: refuses if OWNER_QUIET exists.
usage: n6_cross2x2.py --out DIR --old-exe E --new-exe E --old-net N --new-net N [--new-search-opt K=V ...] --budget 'tc=3+0.03'|'nodes=25000' --pairs 300 --conc 8"""
import argparse,subprocess,sys,json,time
from pathlib import Path
ap=argparse.ArgumentParser()
ap.add_argument('--out',required=True);ap.add_argument('--old-exe',required=True);ap.add_argument('--new-exe',required=True)
ap.add_argument('--old-net',required=True);ap.add_argument('--new-net',required=True)
ap.add_argument('--new-search-opt',action='append',default=[]);ap.add_argument('--budget',required=True)
ap.add_argument('--pairs',type=int,default=300);ap.add_argument('--conc',type=int,default=8)
ap.add_argument('--openings',default='tools/openings/balanced_8ply.txt');ap.add_argument('--sprt',default=str(Path(__file__).with_name('sprt.py')))
ap.add_argument('--control-dir',default=None,help='gen2-run/auto: refuses to start while OWNER_QUIET exists')
a=ap.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
if a.control_dir and (Path(a.control_dir)/'OWNER_QUIET').exists():sys.exit('OWNER_QUIET present: not starting')
kind,val=a.budget.split('=');bud=['--tc',val] if kind=='tc' else ['--nodes',val]
arms={'OO':(a.old_exe,a.old_net,[]),'NO':(a.new_exe,a.old_net,a.new_search_opt),'ON':(a.old_exe,a.new_net,[]),'NN':(a.new_exe,a.new_net,a.new_search_opt)}
pairs=[('NO','OO'),('ON','OO'),('NN','OO'),('NN','NO'),('NN','ON')]
res={}
for c,b in pairs:
    n=f'{c}-vs-{b}';st=out/n
    if (out/f'{n}.done').exists():continue
    ce,cn,co=arms[c];be,bn,bo=arms[b]
    cmd=[sys.executable,'-u',a.sprt,'--candidate',ce,'--baseline',be,'--cand-opt',f'EvalFile={cn}','--base-opt',f'EvalFile={bn}','--cand-opt','Hash=64','--base-opt','Hash=64',
         '--openings',a.openings,'--concurrency',str(a.conc),'--max-pairs',str(a.pairs),'--min-pairs',str(a.pairs),'--no-sprt-stop','--elo0','0','--elo1','15',
         '--state',str(st)+'.jsonl','--pgn',str(st)+'.pgn']+bud
    for o in co:cmd+=['--cand-opt',o]
    for o in bo:cmd+=['--base-opt',o]
    with open(str(st)+'.log','a') as lg:rc=subprocess.call(cmd,stdout=lg,stderr=subprocess.STDOUT)
    if rc==0:(out/f'{n}.done').write_text(time.strftime('%F %T'))
print('2x2 finished (read the .log files; no claim before reading CIs)')
