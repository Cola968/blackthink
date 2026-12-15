#!/usr/bin/env python3
"""Re-apply relabel rule T to a label file that has 400k labels for a superset of rows (pilot: rule 60 -> rule T>=60).
Sets relabel/rule_cp; drops the unused 400k field of rows that fall out of the rule (original file is kept elsewhere).
usage: n6_scale_retrigger.py in.jsonl out.jsonl T"""
import sys,json
T=int(sys.argv[3]);n=0;dropped=0
with open(sys.argv[2],"x") as o:
    for l in open(sys.argv[1]):
        r=json.loads(l);a=r["40000"]
        rel=a["why"]=="accepted" and (a["tactical"] or abs(a["score_cp"])>=T)
        if rel and "400000" not in r:raise SystemExit(f"row {r['id']} needs a 400k label that is missing")
        if not rel and "400000" in r:r.pop("400000");dropped+=1
        r["relabel"]=rel;r["rule_cp"]=T;n+=int(rel);o.write(json.dumps(r,separators=(",",":"))+"\n")
print("rows relabeled",n,"dropped 400k fields",dropped)
