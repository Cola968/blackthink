#!/usr/bin/env python3
"""Quality check of progressive labels (aggregates only). Stratified sample (relabeled / not relabeled) re-evaluated with the
teacher at 1M nodes and Stockfish 1M (external control only). Reports label error of FINAL labels vs 40k-only labels,
weighted by the real relabel share.
usage: n6_scale_qc.py labels.jsonl[,..] selection_dir engine net sf out.json per_stratum workers"""
import sys,json,random,statistics as st
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import chess,chess.engine
from n6_human_pack import load_selection,board_for,PARAMS
labels,sel,engine,net,sf,out,ns,nw=sys.argv[1:9];ns=int(ns);nw=int(nw)
L=[json.loads(l) for f in labels.split(",") for l in open(f)]
m,rows,games=load_selection(Path(sel));byid={r["id"]:r for r in rows}
acc40=[r for r in L if r["40000"]["why"]=="accepted"]
rel=[r for r in acc40 if r["relabel"]]
def final(r):return r["400000"] if r["relabel"] else r["40000"]
final_ok=[r for r in acc40 if final(r)["why"]=="accepted"]
res={"rows":len(L),"accepted_40k":len(acc40),"relabeled":len(rel),"relabel_share_of_accepted":round(len(rel)/len(acc40),3),
     "final_accepted":len(final_ok),"final_accept_rate":round(len(final_ok)/len(L),3),
     "reject_40k":{},"reject_400k_of_relabeled":{}}
for r in L:
    w=r["40000"]["why"]
    if w!="accepted":res["reject_40k"][w]=res["reject_40k"].get(w,0)+1
for r in rel:
    w=r["400000"]["why"]
    if w!="accepted":res["reject_400k_of_relabeled"][w]=res["reject_400k_of_relabeled"].get(w,0)+1
res["tactical_share_40k"]=round(sum(r["40000"]["tactical"] for r in acc40)/len(acc40),3)
rb=[r for r in rel if r["400000"]["why"]=="accepted"]
d=[abs(r["40000"]["score_cp"]-r["400000"]["score_cp"]) for r in rb]
res["pair_relabeled"]={"n":len(rb),"mean_abs_diff":round(st.mean(d),1),"frac>=100":round(sum(x>=100 for x in d)/len(d),3),
    "bestmove_changed":round(sum(r["40000"]["best"]!=r["400000"]["best"] for r in rb)/len(rb),3)}
rnd=random.Random(int(sys.argv[9]) if len(sys.argv)>9 else 11);S1=rnd.sample(rb,min(ns,len(rb)));S0=rnd.sample([r for r in acc40 if not r["relabel"]],min(ns,len(acc40)-len(rel)))
def ref(block):
    o=[]
    with chess.engine.SimpleEngine.popen_uci(engine,timeout=300) as e,chess.engine.SimpleEngine.popen_uci(sf,timeout=300) as s:
        e.configure({k:v for k,v in {"EvalFile":net,"Threads":1,"Hash":64,"Move Overhead":0,**PARAMS}.items() if k in e.options});s.configure({"Threads":1,"Hash":64})
        for r in block:
            b=board_for(byid[r["id"]],games[byid[r["id"]]["game_index"]])
            t=e.analyse(b,chess.engine.Limit(nodes=1000000),game=object());f=s.analyse(b,chess.engine.Limit(nodes=1000000),game=object())
            o.append((r["id"],t["score"].pov(b.turn).score(mate_score=10000),f["score"].pov(b.turn).score(mate_score=10000),t["pv"][0].uci()))
    return o
samp=S1+S0;blocks=[samp[i::nw] for i in range(nw)]
with ThreadPoolExecutor(nw) as p:refs={i:(t,f,mv) for part in p.map(ref,blocks) for i,t,f,mv in part}
cl=lambda x:max(-1000,min(1000,x))
def err(rs,get,k):
    x=[abs(cl(get(r)["score_cp"])-cl(refs[r["id"]][k])) for r in rs];return x
def mae(x):return round(st.mean(x),1)
out_s={}
for name,rs in (("relabeled",S1),("not_relabeled",S0)):
    out_s[name]={"n":len(rs),"label40k_vs_teacher1M_MAE":mae(err(rs,lambda r:r["40000"],0)),"label40k_vs_SF1M_MAE":mae(err(rs,lambda r:r["40000"],1))}
    if name=="relabeled":
        out_s[name].update({"label400k_vs_teacher1M_MAE":mae(err(rs,lambda r:r["400000"],0)),"label400k_vs_SF1M_MAE":mae(err(rs,lambda r:r["400000"],1)),
            "bestmove_agree_1M_40k":round(sum(r["40000"]["best"]==refs[r["id"]][2] for r in rs)/len(rs),3),
            "bestmove_agree_1M_400k":round(sum(r["400000"]["best"]==refs[r["id"]][2] for r in rs)/len(rs),3)})
res["strata"]=out_s
w=res["relabel_share_of_accepted"]
res["weighted_MAE_vs_teacher1M"]={"final_progressive":round(w*out_s["relabeled"]["label400k_vs_teacher1M_MAE"]+(1-w)*out_s["not_relabeled"]["label40k_vs_teacher1M_MAE"],1),
    "all_40k_only":round(w*out_s["relabeled"]["label40k_vs_teacher1M_MAE"]+(1-w)*out_s["not_relabeled"]["label40k_vs_teacher1M_MAE"],1)}
res["weighted_MAE_vs_SF1M"]={"final_progressive":round(w*out_s["relabeled"]["label400k_vs_SF1M_MAE"]+(1-w)*out_s["not_relabeled"]["label40k_vs_SF1M_MAE"],1),
    "all_40k_only":round(w*out_s["relabeled"]["label40k_vs_SF1M_MAE"]+(1-w)*out_s["not_relabeled"]["label40k_vs_SF1M_MAE"],1)}
Path(out).write_text(json.dumps(res,indent=1));print(json.dumps(res,indent=1))
