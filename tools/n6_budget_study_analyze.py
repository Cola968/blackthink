#!/usr/bin/env python3
"""Aggregate analysis of n6_budget_study.py output (aggregates only; no FENs printed)."""
import sys,json,statistics as st,random
rows=[json.loads(l) for l in open(sys.argv[1])]
CL=1000
def clip(x):return max(-CL,min(CL,x))
def q(xs,p):
    xs=sorted(xs);return xs[min(len(xs)-1,int(p*len(xs)))] if xs else None
def pair(rs,a,b):
    d=[clip(r[a[0]][a[1]]["cp"])-clip(r[b[0]][b[1]]["cp"]) for r in rs]
    ad=[abs(x) for x in d]
    flips=[(clip(r[a[0]][a[1]]["cp"])>50 and clip(r[b[0]][b[1]]["cp"])<-50) or (clip(r[a[0]][a[1]]["cp"])<-50 and clip(r[b[0]][b[1]]["cp"])>50) for r in rs]
    mv=[r[a[0]][a[1]]["move"]!=r[b[0]][b[1]]["move"] for r in rs]
    return {"n":len(rs),"mean_diff_cp":round(st.mean(d),1),"median_diff":round(st.median(d),1),"mean_abs":round(st.mean(ad),1),
            "p90_abs":q(ad,.9),"frac_abs>=50":round(sum(x>=50 for x in ad)/len(ad),3),"frac_abs>=100":round(sum(x>=100 for x in ad)/len(ad),3),
            "frac_abs>=150":round(sum(x>=150 for x in ad)/len(ad),3),"sign_flips":sum(flips),"bestmove_changed":round(sum(mv)/len(mv),3)}
def vs_sf(rs,a):
    d=[clip(r[a[0]][a[1]]["cp"])-clip(r["sf"]["cp"]) for r in rs];ad=[abs(x) for x in d]
    return {"mean_bias_vs_SF_cp":round(st.mean(d),1),"MAE":round(st.mean(ad),1),"frac_abs>=150":round(sum(x>=150 for x in ad)/len(ad),3)}
def boot(rs,a,b,n=2000):
    rnd=random.Random(1);d=[clip(r[a[0]][a[1]]["cp"])-clip(r[b[0]][b[1]]["cp"]) for r in rs]
    m=sorted(st.mean(rnd.choices(d,k=len(d))) for _ in range(n));return [round(m[int(.025*n)],1),round(m[int(.975*n)],1)]
out={"n":len(rows),"by_cat":{c:sum(r["category"]==c for r in rows) for c in ("tactical","quiet")}}
for name,rs in (("all",rows),("tactical",[r for r in rows if r["category"]=="tactical"]),("quiet",[r for r in rows if r["category"]=="quiet"])):
    o={}
    T=lambda n:("teacher",str(n));H=lambda n:("h512",str(n))
    for a,b in ((T(40000),T(400000)),(T(400000),T(1000000)),(T(40000),T(1000000))):
        k=f"teacher {a[1]} - {b[1]}";o[k]=pair(rs,a,b);o[k]["mean_diff_ci95"]=boot(rs,a,b)
    for a,b in ((H(25000),H(400000)),(H(400000),H(1000000)),(H(25000),H(1000000))):
        k=f"h512 {a[1]} - {b[1]}";o[k]=pair(rs,a,b)
    o["h512 25000 - teacher 40000"]=pair(rs,H(25000),T(40000));o["h512 1M - teacher 1M"]=pair(rs,H(1000000),T(1000000))
    o["vs_SF1M"]={f"teacher {n}":vs_sf(rs,T(n)) for n in (40000,400000,1000000)};o["vs_SF1M"].update({f"h512 {n}":vs_sf(rs,H(n)) for n in (25000,400000,1000000)})
    g={}
    for k,n in (("teacher",40000),("teacher",400000),("teacher",1000000),("h512",25000),("h512",400000),("h512",1000000)):
        g[f"{k} {n}"]={"gross":sum(r[k][str(n)]["gross"] for r in rs),"mean_loss_cp":round(st.mean(r[k][str(n)]["loss"] for r in rs),1)}
    o["gross"]=g;out[name]=o
# eval-vs-search split
sp={}
for k,n in (("teacher",40000),("h512",25000)):
    gs=[r for r in rows if r[k][str(n)]["gross"]];res={"gross":len(gs),"sf_best_not_found":0,"search_miss(forced best scores >= chosen)":0,"eval_or_depth(forced best scores < chosen)":0,"fixed_by_more_nodes_400k":0,"fixed_by_1M":0}
    for r in gs:
        v=r[k][str(n)]
        if "forced_best" in v:
            res["sf_best_not_found"]+=1
            if v["forced_best"]["cp"]>=v["forced_best"]["chosen_cp"]:res["search_miss(forced best scores >= chosen)"]+=1
            else:res["eval_or_depth(forced best scores < chosen)"]+=1
        res["fixed_by_more_nodes_400k"]+=not r[k]["400000"]["gross"];res["fixed_by_1M"]+=not r[k]["1000000"]["gross"]
    sp[f"{k} {n}"]=res
out["eval_vs_search"]=sp
print(json.dumps(out,indent=1))
