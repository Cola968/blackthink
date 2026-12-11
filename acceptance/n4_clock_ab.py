#!/usr/bin/env python3
"""Offline, serial UCI A/B clock probe; no bot/API/config/training changes."""
import argparse
import hashlib
import json
from pathlib import Path
import queue
import re
import statistics
import subprocess
import threading
import time
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n4_live_preflight import checked_file, validate_loaded

FENS = (
    'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
    'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1',
    '8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1',
)

class Engine:
    def __init__(self, path, net, hidden):
        self.proc=subprocess.Popen([str(path)],cwd=path.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',bufsize=1)
        self.q=queue.Queue()
        def read():
            for l in self.proc.stdout:self.q.put(l.strip())
            self.q.put(None)
        threading.Thread(target=read,daemon=True).start()
        try:
            self.send('uci'); lines=self.until('uciok'); opts={m[1] for l in lines if (m:=re.match(r'option name (.+?) type ',l))}
            if not {'EvalFile','EvalMode','Hash','Move Overhead'}<=opts:raise ValueError('required options missing')
            for name,val in [('Hash',16),('Move Overhead',0),('EvalMode','nnue'),('EvalFile',net)]:self.send(f'setoption name {name} value {val}')
            if 'Threads' in opts:self.send('setoption name Threads value 1')
            if 'Ponder' in opts:self.send('setoption name Ponder value false')
            if 'SyzygyPath' in opts:self.send('setoption name SyzygyPath value <empty>')
            self.send('isready'); lines=self.until('readyok'); self.send('position startpos'); self.send('eval'); self.send('isready'); lines+=self.until('readyok')
            validate_loaded(lines,hidden)
        except BaseException:
            self.close();raise
    def send(self,s):
        if '\r' in s or '\n' in s:raise ValueError('invalid command')
        self.proc.stdin.write(s+'\n');self.proc.stdin.flush()
    def until(self,prefix,timeout=30):
        deadline=time.monotonic()+timeout;lines=[]
        while True:
            try:l=self.q.get(timeout=max(0,deadline-time.monotonic()))
            except queue.Empty as e:raise TimeoutError(prefix) from e
            if l is None:raise RuntimeError('engine exited')
            lines.append(l)
            if l.startswith(prefix):return lines
    def probe(self,fen,command):
        self.send('ucinewgame');self.send('position fen '+fen);self.send('isready');self.until('readyok')
        t=time.perf_counter_ns();self.send(command);lines=self.until('bestmove ');ms=(time.perf_counter_ns()-t)/1e6
        best=lines[-1].split()[1]
        if not re.fullmatch(r'[a-h][1-8][a-h][1-8][qrbn]?',best):raise ValueError('invalid bestmove')
        info=[x for x in lines if x.startswith('info depth ') and ' pv ' in x and not re.search(r'\b(lowerbound|upperbound)\b',x)]
        last=info[-1] if info else ''
        def field(name):
            m=re.search(r'\b'+name+r' (\d+)',last);return int(m[1]) if m else None
        score=re.search(r'\bscore (cp|mate) (-?\d+)',last)
        return {'wall_ms':ms,'bestmove':best,'depth':field('depth'),'nodes':field('nodes'),'score':list(score.groups()) if score else None,'pv':last.split(' pv ',1)[1] if last else None}
    def close(self):
        if self.proc.poll() is None:
            try:self.send('quit');self.proc.wait(timeout=2)
            except (OSError,subprocess.TimeoutExpired):self.proc.kill();self.proc.wait()
        self.proc.stdin.close();self.proc.stdout.close()

def summary(rows,budget):
    xs=sorted(r['wall_ms'] for r in rows)
    import math
    return {'n':len(xs),'median_ms':statistics.median(xs),'p95_ms':xs[math.ceil(.95*len(xs))-1], 'max_ms':max(xs),'exceed_budget':sum(x>budget for x in xs),'no_completed_iteration':sum(r['depth'] is None for r in rows)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['baseline','baseline-sha256','candidate','candidate-sha256','net','net-sha256','out']:p.add_argument('--'+name,required=True)
    p.add_argument('--hidden',type=int,default=256);p.add_argument('--repeats',type=int,default=20)
    a=p.parse_args()
    if not 1<=a.repeats<=1000:p.error('repeats must be 1..1000')
    out=Path(a.out).resolve()
    if out.exists():p.error('output already exists')
    paths={'baseline':checked_file(a.baseline,a.baseline_sha256),'candidate':checked_file(a.candidate,a.candidate_sha256),'net':checked_file(a.net,a.net_sha256)}
    if a.baseline_sha256.lower()==a.candidate_sha256.lower():p.error('identical binaries')
    if sys.platform=='win32':
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0001|0x0002)
    engines={}; report={'platform':sys.platform,'hashes':{k:getattr(a,k+'_sha256') for k in paths},'repeats_per_fen':a.repeats,'rows':[],'fixed_depth':[]}
    try:
        for k in ('baseline','candidate'):engines[k]=Engine(paths[k],paths['net'],a.hidden)
        for budget in (1,5,20,100):
            for i in range(a.repeats):
                for f,fen in enumerate(FENS):
                    for k in (('baseline','candidate') if (i+f)%2==0 else ('candidate','baseline')):
                        report['rows'].append({'engine':k,'budget_ms':budget,'fen_index':f,'repeat':i,**engines[k].probe(fen,f'go movetime {budget}')})
        for f,fen in enumerate(FENS):
            pair={k:engines[k].probe(fen,'go depth 8') for k in engines}
            keys=('bestmove','depth','nodes','score','pv'); parity=all(pair['baseline'][x]==pair['candidate'][x] and pair['baseline'][x] is not None for x in keys)
            report['fixed_depth'].append({'fen_index':f,'parity':parity,**pair})
        report['summary']={k:{str(b):summary([r for r in report['rows'] if r['engine']==k and r['budget_ms']==b],b) for b in (1,5,20,100)} for k in engines}
        for k,path in paths.items():checked_file(path,getattr(a,k+'_sha256'))
        report['status']='PASS_PARITY' if all(r['parity'] for r in report['fixed_depth']) else 'FAIL_PARITY'
    finally:
        for eng in engines.values():eng.close()
    with out.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
    print(json.dumps({'status':report['status'],'summary':report['summary'],'report':str(out)},indent=2))
    if report['status']!='PASS_PARITY':sys.exit(1)

if __name__=='__main__':main()
