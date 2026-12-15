#!/usr/bin/env python3
"""Paired teacher labels (same positions, 40k and 400k nodes) for a human-pack selection.
Own teacher only (exact N5.1 exe + C_R2, pinned flags, 1 thread, 16 MB hash). Tactical best moves are
KEPT (flagged), mates / |cp|>1000 / bounds recorded as rejected. Resumable range files; no pack, no training."""
import argparse,json,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from n6_human_pack import (load_selection,recheck_exclusions,source_review,label_block,sha,ENGINE_SHA,
                           PARAMS,board_for)
from n6_wdl_pilot import TEACHER_SHA
BUDGETS=(40000,400000)
def pair_block(engine,net,block,games):
    res={n:{r["id"]:(l,w) for r,l,w in label_block(engine,net,block,games,n,False)} for n in BUDGETS}
    out=[]
    for r in block:
        rec={"id":r["id"],"game_index":r["game_index"],"split":r["split"],"wdl":r["wdl"]}
        for n in BUDGETS:
            l,w=res[n][r["id"]];rec[str(n)]={"why":w,**(l or {})}
        b=board_for(r,games[r["game_index"]])
        for n in BUDGETS:
            if rec[str(n)]["why"]=="accepted":
                m=b.parse_uci(rec[str(n)]["best"]);rec[str(n)]["tactical"]=bool(b.is_capture(m) or m.promotion)
        out.append(rec)
    return out
def main():
    p=argparse.ArgumentParser()
    for k in ("engine","net","selection","out","source-pgn","source-review","exclude-game-hashes"):p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--exclude-csv",type=Path,nargs="+",required=True)
    p.add_argument("--start",type=int,required=True);p.add_argument("--end",type=int,required=True)
    p.add_argument("--workers",type=int,default=8);p.add_argument("--execute",action="store_true");p.add_argument("--exclusive-cpu-confirmed",action="store_true")
    a=p.parse_args()
    if not (a.execute and a.exclusive_cpu_confirmed):raise SystemExit("needs explicit CPU handoff")
    if sha(a.engine)!=ENGINE_SHA or sha(a.net)!=TEACHER_SHA:raise SystemExit("exact teacher required")
    m,rows,games=load_selection(a.selection.resolve())
    if sha(a.source_pgn)!=m["pgn_sha256"] or source_review(a.source_pgn,a.source_review)!=m["source_review"]:raise SystemExit("source differs")
    recheck_exclusions(m,rows,games,a.exclude_csv,a.exclude_game_hashes)
    a.out.mkdir(parents=True,exist_ok=True);dst=a.out/f"labels-{a.start}-{a.end}.jsonl"
    if dst.exists():raise SystemExit("range exists")
    sub=rows[a.start:a.end];blocks=[sub[i:i+128] for i in range(0,len(sub),128)]
    with ThreadPoolExecutor(a.workers) as pool,dst.open("x") as o:
        for i,res in enumerate(pool.map(lambda b:pair_block(a.engine,a.net,b,games),blocks),1):
            for r in res:o.write(json.dumps(r,separators=(",",":"))+"\n")
            o.flush()
            if i%10==0 or i==len(blocks):print(json.dumps({"blocks":i,"of":len(blocks)}),flush=True)
    print("done",dst,sha(dst))
main()
