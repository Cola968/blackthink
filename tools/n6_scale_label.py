#!/usr/bin/env python3
"""Progressive teacher labeling (Stage 0). Own teacher only (exact N5.1 exe + C_R2, pinned flags, 1 thread, 16 MB hash).
Every row is labeled at 40k nodes. Rows that are uncertain by the pre-declared rule are relabeled at 400k nodes:
    relabel = tactical best move (capture/promotion) OR |score_40k| >= REL_CP
Rule chosen on the paired 40k/400k training labels (63,840 rows, no suite data): REL_CP=150 relabels 50 % and covers
83 % of the squared 40k-vs-400k error mass. Final label = 400k score if relabeled else 40k score.
Resumable ranges (--start/--end); output labels-<start>-<end>.jsonl in selection order. No pack, no training."""
import argparse,json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from n6_human_pack import (load_selection,recheck_exclusions,source_review,label_block,sha,ENGINE_SHA,board_for)
from n6_wdl_pilot import TEACHER_SHA
LOW,HIGH,REL_CP=40000,400000,80  # default; amended after pilot gates v1 (150: MAE 21.0>20) and v2 (60: relabel share 0.741>0.70), see N6-STAGE0-PROGRESS
def block_labels(engine,net,block,games,rel_cp=REL_CP):
    first={r["id"]:(l,w) for r,l,w in label_block(engine,net,block,games,LOW,False)}
    recs={};need=[]
    for r in block:
        l,w=first[r["id"]];rec={"id":r["id"],"game_index":r["game_index"],"split":r["split"],"wdl":r["wdl"],str(LOW):{"why":w,**(l or {})},"relabel":False,"rule_cp":rel_cp}
        if w=="accepted":
            b=board_for(r,games[r["game_index"]]);m=b.parse_uci(l["best"]);rec[str(LOW)]["tactical"]=bool(b.is_capture(m) or m.promotion)
            if rec[str(LOW)]["tactical"] or abs(l["score_cp"])>=rel_cp:rec["relabel"]=True;need.append(r)
        recs[r["id"]]=rec
    if need:
        for r,l,w in label_block(engine,net,need,games,HIGH,False):
            rec=recs[r["id"]];rec[str(HIGH)]={"why":w,**(l or {})}
            if w=="accepted":
                b=board_for(r,games[r["game_index"]]);m=b.parse_uci(l["best"]);rec[str(HIGH)]["tactical"]=bool(b.is_capture(m) or m.promotion)
    return [recs[r["id"]] for r in block]
def main():
    p=argparse.ArgumentParser()
    for k in ("engine","net","selection","out","source-pgn","source-review","exclude-game-hashes"):p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--exclude-csv",type=Path,nargs="+",required=True)
    p.add_argument("--start",type=int,required=True);p.add_argument("--end",type=int,required=True)
    p.add_argument("--rel-cp",type=int,default=REL_CP);p.add_argument("--workers",type=int,default=8);p.add_argument("--execute",action="store_true");p.add_argument("--exclusive-cpu-confirmed",action="store_true")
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
        for i,res in enumerate(pool.map(lambda b:block_labels(a.engine,a.net,b,games,a.rel_cp),blocks),1):
            for r in res:o.write(json.dumps(r,separators=(",",":"))+"\n")
            o.flush()
            if i%20==0 or i==len(blocks):print(json.dumps({"blocks":i,"of":len(blocks)}),flush=True)
    print("done",dst,sha(dst))
if __name__=="__main__":main()
