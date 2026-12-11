#!/usr/bin/env python3
"""Own-network opening probe using complete move history and independent root searches.
No external evaluation, PGN engine tags, training data or book recommendations.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import time
import queue
import threading
import hashlib

# Completed public game cQNax9CI, Blackthink as Black. Only board moves;
# no Stockfish evaluations or recommendations are ingested.
HYPER = 'e2e4 c7c5 g1f3 b8c6 f1b5 g8f6 b1c3 a7a6 b5c6 d7c6 e1g1 g7g6 e4e5 f6d7 f1e1 f8g7 e5e6 f7e6 d1e2 d7f8 e2c4 b7b6 d2d3 a6a5 c4e4 c8b7 c1f4 g7f6'.split()
MOVE = re.compile(r'[a-h][1-8][a-h][1-8][qrbn]?\Z')

def sha(path):
    with open(path, 'rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()

def cases():
    return [{'name': 'hyperdalix-%d-black' % (i//2+1), 'history': HYPER[:i], 'played': HYPER[i]} for i in range(1,len(HYPER),2)]

class Engine:
    def __init__(self, exe, net, options):
        self.p = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        self.q = queue.Queue()
        def pump():
            for line in self.p.stdout: self.q.put(line.strip())
            self.q.put(None)
        threading.Thread(target=pump, daemon=True).start()
        try:
            self.send('uci'); lines = self.until('uciok')
            names = {m.group(1).lower():m.group(1) for l in lines if (m:=re.match(r'option name (.+?) type ',l))}
            if 'evalfile' not in names: raise ValueError('EvalFile unsupported')
            defaults = {'EvalFile': str(net), 'EvalMode':'nnue', 'Threads':'1', 'Hash':'64', 'Ponder':'false', 'SyzygyPath':'<empty>'}
            for name,value in options.items():
                if name.lower() in {k.lower() for k in defaults}: raise ValueError('cannot override pinned option '+name)
                if name.lower() not in names: raise ValueError('unsupported option '+name)
                defaults[name]=value
            for name,value in defaults.items():
                if name.lower() in names: self.send(f'setoption name {names[name.lower()]} value {value}')
            self.send('isready'); ready = self.until('readyok')
            if not any('EvalFile loaded' in l for l in ready): raise ValueError('network not confirmed loaded')
            self.send('position startpos'); self.send('eval')
            lines = self.until('info string eval ',prefix=True)
            if not any('(side to move, NNUE)' in l for l in lines): raise ValueError('pure NNUE not confirmed')
        except BaseException:
            self.close(); raise
    def send(self,s):
        if '\n' in s or '\r' in s: raise ValueError('multiline UCI command')
        self.p.stdin.write(s+'\n'); self.p.stdin.flush()
    def until(self, marker, prefix=False, timeout=60):
        lines=[]; deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            line=self.q.get(timeout=max(.001,deadline-time.monotonic()))
            if line is None: raise RuntimeError('engine exited')
            lines.append(line)
            if (line.startswith(marker) if prefix else line==marker): return lines
        raise TimeoutError(marker)
    def search(self, history, budget, played=None):
        if not all(MOVE.fullmatch(m) for m in history+([played] if played else [])): raise ValueError('invalid move syntax')
        self.send('ucinewgame'); self.send('isready'); self.until('readyok')
        # Validate even the restricted move with the engine's own legal parser.
        for moves in ([history,history+[played]] if played else [history]):
            self.send('position startpos'+(' moves '+' '.join(moves) if moves else ''))
            self.send('isready'); lines=self.until('readyok')
            if any('illegal move' in l or 'invalid ' in l for l in lines): raise ValueError('illegal move history')
        self.send('position startpos'+(' moves '+' '.join(history) if history else ''))
        self.send('d'); fen=self.until('info string fen ',prefix=True)[-1].removeprefix('info string fen ')
        self.send(f'go nodes {budget}'+(' searchmoves '+played if played else ''))
        lines=self.until('bestmove ',prefix=True,timeout=180)
        best=lines[-1].split()[1]
        if not MOVE.fullmatch(best) or (played and best!=played): raise ValueError('invalid/restriction-violating bestmove')
        infos=[l for l in lines if l.startswith('info depth ') and ' score ' in l and ' pv ' in l]
        if not infos: raise ValueError('no completed iteration')
        t=infos[-1].split(); score=t[t.index('score')+1:t.index('score')+3]; pv=t[t.index('pv')+1:]
        if 'lowerbound' in t or 'upperbound' in t or not pv or pv[0]!=best: raise ValueError('inexact or inconsistent PV')
        return {'fen':fen,'bestmove':best,'score_type':score[0],'score':int(score[1]),'depth':int(t[t.index('depth')+1]),'completed_iteration_nodes':int(t[t.index('nodes')+1]),'pv':pv}
    def close(self):
        try: self.send('quit'); self.p.wait(timeout=5)
        except Exception: self.p.kill(); self.p.wait()
        self.p.stdin.close(); self.p.stdout.close()

def compare(engine, case, budget):
    best=engine.search(case['history'],budget)
    forced=engine.search(case['history'],budget,case['played'])
    if best['fen']!=forced['fen']: raise ValueError('position mismatch')
    gap=best['score']-forced['score'] if best['score_type']==forced['score_type']=='cp' and best['bestmove']!=case['played'] else None
    return {'case':case['name'],'played':case['played'],'budget':budget,'best':best,'played_search':forced,'screening_gap_cp':gap}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--engine',type=Path,required=True); p.add_argument('--net',type=Path,required=True); p.add_argument('--net-sha256',required=True); p.add_argument('--nodes',type=int,nargs='+',default=[100000,1000000]); p.add_argument('--option',action='append',nargs=2,default=[]); p.add_argument('--output',type=Path,required=True); p.add_argument('--cases',type=Path)
    a=p.parse_args(); exe=a.engine.resolve(strict=True); net=a.net.resolve(strict=True); identity={'engine_sha256':sha(exe),'net_sha256':sha(net)}
    if identity['net_sha256']!=a.net_sha256.lower(): p.error('network hash mismatch')
    if any(n<1 for n in a.nodes): p.error('positive node limits required')
    if a.output.exists(): p.error('output already exists')
    options=dict(a.option); items=json.loads(a.cases.read_text()) if a.cases else cases(); results=[]
    e=Engine(exe,net,options)
    try:
        for c in items:
            for n in a.nodes:
                r=compare(e,c,n); results.append(r); print(json.dumps(r),flush=True)
    finally: e.close()
    if identity!={'engine_sha256':sha(exe),'net_sha256':sha(net)}: raise ValueError('input changed')
    with a.output.open('x',encoding='utf-8') as f: json.dump({'identity':identity,'options':options,'cases':items,'results':results,'note':'Independent root searches, different node allocation; screening, not truth or live Elo.'},f,indent=2)
if __name__=='__main__': main()
