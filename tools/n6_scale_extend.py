#!/usr/bin/env python3
"""Extend a pilot label file to the amended relabel rule (REL_CP): rows accepted at 40k, not yet relabeled, with |score_40k| >= REL_CP
get a 400k label. Original file stays untouched; writes a merged file. usage: n6_scale_extend.py orig.jsonl merged.jsonl selection engine net workers"""
import sys,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from n6_human_pack import load_selection,label_block,board_for
from n6_scale_label import HIGH,REL_CP
orig,merged,sel,engine,net,nw=sys.argv[1],sys.argv[2],Path(sys.argv[3]),sys.argv[4],sys.argv[5],int(sys.argv[6])
m,rows,games=load_selection(sel);byid={r["id"]:r for r in rows}
L=[json.loads(l) for l in open(orig)]
need=[r for r in L if r["40000"]["why"]=="accepted" and not r["relabel"] and abs(r["40000"]["score_cp"])>=REL_CP]
print("extend rows",len(need),flush=True)
blocks=[[byid[r["id"]] for r in need[i:i+128]] for i in range(0,len(need),128)]
new={}
with ThreadPoolExecutor(nw) as pool:
    for res in pool.map(lambda b:label_block(engine,net,b,games,HIGH,False),blocks):
        for r,l,w in res:
            rec={"why":w,**(l or {})}
            if w=="accepted":
                b=board_for(r,games[r["game_index"]]);mv=b.parse_uci(l["best"]);rec["tactical"]=bool(b.is_capture(mv) or mv.promotion)
            new[r["id"]]=rec
with open(merged,"x") as o:
    for r in L:
        if r["id"] in new:r=dict(r,relabel=True,**{"400000":new[r["id"]]})
        o.write(json.dumps(r,separators=(",",":"))+"\n")
print("merged written",len(L),"extended",len(new))
