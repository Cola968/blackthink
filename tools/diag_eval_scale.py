#!/usr/bin/env python3
"""Diagnostic (read-only): engine evaluation vs search labels on self-play samples (not held out: most are in the training split): scale, sign, colour-flip symmetry, MSE.
  diag_eval_scale.py ENGINE NET.bnn   (games from /home/user/nnue-data/n1-run3, fixed sample seed)  docs/V0.5/STRENGTH-PLAN.md 1a"""
import subprocess,sys,glob,json,random,math
import numpy as np, chess
eng,net=sys.argv[1],sys.argv[2]
random.seed(5); files=sorted(glob.glob("/home/user/nnue-data/n1-run3/games/*.json")); random.shuffle(files)
S=[]
for f in files[:300]:
    g=json.load(open(f))
    for s in g["samples"][::3]:
        (S.append((s["fen"],s["score_cp"],s["mate"])) if s["score_cp"] is not None else None)
random.shuffle(S); S=S[:1500]
p=subprocess.Popen([eng],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
def send(s): p.stdin.write(s+"\n"); p.stdin.flush()
def rd(prefix):
    while True:
        l=p.stdout.readline()
        if l.startswith(prefix) : return l
send("uci"); rd("uciok"); send("setoption name EvalFile value "+net); l=rd("info string EvalFile"); print(l.strip())
def ev(fen):
    send("position fen "+fen); send("eval")
    a=rd("info string eval ")  # nnue
    b=rd("info string eval classical")
    return int(a.split()[3]), int(b.split()[4])
def flip(fen):
    b=chess.Board(fen); m=b.mirror(); return m.fen()
rows=[]
for fen,sc,mate in S:
    n,c=ev(fen); n2,c2=ev(flip(fen))
    stm=chess.Board(fen).turn
    rows.append((n,c,sc,mate is not None,n2,c2,stm))
a=np.array([(r[0],r[1],r[2],r[4],r[5]) for r in rows],float); mt=np.array([r[3] for r in rows]); stm=np.array([r[6] for r in rows])
print("N",len(rows),"mate-labelled",mt.sum())
print("label score_cp: sign convention check -- corr(label, classical)=%.3f corr(label,net)=%.3f"%(np.corrcoef(a[:,2],a[:,1])[0,1],np.corrcoef(a[:,2],a[:,0])[0,1]))
sl=lambda x,y:(x*y).sum()/(x*x).sum()
print("slope label~net %.3f  label~classical %.3f  net~classical %.3f"%(sl(a[:,0],a[:,2]),sl(a[:,1],a[:,2]),sl(a[:,1],a[:,0])))
print("colour-flip |net-net'| mean %.1f max %.0f ; classical %.1f max %.0f"%(abs(a[:,0]-a[:,3]).mean(),abs(a[:,0]-a[:,3]).max(),abs(a[:,1]-a[:,4]).mean(),abs(a[:,1]-a[:,4]).max()))
print("sign agree net/label %.3f classical/label %.3f"%((np.sign(a[:,0])==np.sign(a[:,2]))[abs(a[:,2])>50].mean(),(np.sign(a[:,1])==np.sign(a[:,2]))[abs(a[:,2])>50].mean()))
print("mean net-label: white-to-move %.1f black-to-move %.1f"%((a[:,0]-a[:,2])[stm].mean(),(a[:,0]-a[:,2])[~stm].mean()))
print("std eval: net %.0f classical %.0f label %.0f ; max|net| %.0f"%(a[:,0].std(),a[:,1].std(),a[:,2].std(),abs(a[:,0]).max()))
sg=lambda x:1/(1+np.exp(-x/400))
for nm,x in (("net",a[:,0]),("classical",a[:,1])): print("MSE vs label sigmoid:",nm,"%.5f"%((sg(x)-sg(a[:,2]))**2).mean())
send("quit")
