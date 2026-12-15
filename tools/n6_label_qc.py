#!/usr/bin/env python3
"""Quality of paired 40k/400k labels: pair statistics + improvement vs teacher-1M and Stockfish-1M on a random sample.
usage: n6_label_qc.py labels.jsonl selection_dir engine net sf out.json sample workers   (aggregates only)"""
import sys,json,random,statistics as st
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import chess,chess.engine
from n6_human_pack import load_selection,board_for,PARAMS
labels,sel,engine,net,sf,out,ns,nw=sys.argv[1:9];ns=int(ns);nw=int(nw)
L=[json.loads(l) for f in labels.split(",") for l in open(f)]
m,rows,games=load_selection(Path(sel));byid={r["id"]:r for r in rows}
def acc(r,n):return r[str(n)]["why"]=="accepted"
both=[r for r in L if acc(r,40000) and acc(r,400000)]
res={"rows":len(L),"accepted_40k":sum(acc(r,40000) for r in L),"accepted_400k":sum(acc(r,400000) for r in L),"accepted_both":len(both),
     "reject_40k":{},"reject_400k":{}}
for n in (40000,400000):
    for r in L:
        w=r[str(n)]["why"]
        if w!="accepted":res[f"reject_{n//1000}k"][w]=res[f"reject_{n//1000}k"].get(w,0)+1
def stats(rs):
    d=[r["40000"]["score_cp"]-r["400000"]["score_cp"] for r in rs];ad=[abs(x) for x in d]
    flips=sum((r["40000"]["score_cp"]>50 and r["400000"]["score_cp"]<-50) or (r["40000"]["score_cp"]<-50 and r["400000"]["score_cp"]>50) for r in rs)
    return {"n":len(rs),"mean_40k_minus_400k":round(st.mean(d),1),"mean_abs":round(st.mean(ad),1),"frac>=100":round(sum(x>=100 for x in ad)/len(ad),3),
            "frac>=150":round(sum(x>=150 for x in ad)/len(ad),3),"sign_flips":flips,"bestmove_changed":round(sum(r["40000"]["best"]!=r["400000"]["best"] for r in rs)/len(rs),3)}
res["pair_all"]=stats(both)
res["pair_tactical400"]=stats([r for r in both if r["400000"]["tactical"]]);res["pair_quiet400"]=stats([r for r in both if not r["400000"]["tactical"]])
res["tactical_share_400k"]=round(sum(r["400000"]["tactical"] for r in both)/len(both),3)
rnd=random.Random(5);samp=rnd.sample(both,min(ns,len(both)))
def ref(block):
    out=[]
    with chess.engine.SimpleEngine.popen_uci(engine,timeout=300) as e,chess.engine.SimpleEngine.popen_uci(sf,timeout=300) as s:
        e.configure({k:v for k,v in {"EvalFile":net,"Threads":1,"Hash":64,"Move Overhead":0,**PARAMS}.items() if k in e.options});s.configure({"Threads":1,"Hash":64})
        for r in block:
            b=board_for(byid[r["id"]],games[byid[r["id"]]["game_index"]])
            t=e.analyse(b,chess.engine.Limit(nodes=1000000),game=object());f=s.analyse(b,chess.engine.Limit(nodes=1000000),game=object())
            out.append((r["id"],t["score"].pov(b.turn).score(mate_score=10000),f["score"].pov(b.turn).score(mate_score=10000),t["pv"][0].uci()))
    return out
blocks=[samp[i::nw] for i in range(nw)]
with ThreadPoolExecutor(nw) as p:refs={i:(t,f,mv) for part in p.map(ref,blocks) for i,t,f,mv in part}
cl=lambda x:max(-1000,min(1000,x))
def vs(rs,n,k):
    d=[cl(r[str(n)]["score_cp"])-cl(refs[r["id"]][k]) for r in rs];ad=[abs(x) for x in d]
    return {"mean_bias":round(st.mean(d),1),"MAE":round(st.mean(ad),1),"frac>=100":round(sum(x>=100 for x in ad)/len(ad),3),"frac>=150":round(sum(x>=150 for x in ad)/len(ad),3)}
for name,rs in (("sample_all",samp),("sample_tactical",[r for r in samp if r["400000"]["tactical"]]),("sample_quiet",[r for r in samp if not r["400000"]["tactical"]])):
    res[name]={"n":len(rs),**{f"{n//1000}k_vs_teacher1M":vs(rs,n,0) for n in (40000,400000)},**{f"{n//1000}k_vs_SF1M":vs(rs,n,1) for n in (40000,400000)},
        "bestmove_agree_teacher1M_40k":round(sum(r["40000"]["best"]==refs[r["id"]][2] for r in rs)/len(rs),3),
        "bestmove_agree_teacher1M_400k":round(sum(r["400000"]["best"]==refs[r["id"]][2] for r in rs)/len(rs),3)}
Path(out).write_text(json.dumps(res,indent=1));print(json.dumps(res,indent=1))
