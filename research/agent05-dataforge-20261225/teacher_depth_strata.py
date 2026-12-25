#!/usr/bin/env python3
"""Exploratory E070 dev-only teacher-depth strata; same Gen13 200k proxy, no Elo/gate/new fit.
Read-only. Uses only E055/E070 existing fresh research receipts. No protected data."""
import csv,collections,json,hashlib,math,sys
from pathlib import Path
from quality_gate import replay,stratum,sha,need
ROOT=Path(sys.argv[1] if len(sys.argv)>1 else ".")
F=ROOT/"day25-expansion/fresh-pilot"
A=ROOT/"day25-expansion/fresh80k"
g=json.loads((A/"FRESH80K-GATE.json").read_text())
need(sha(A/"MATCHED-FRESH80K-ROWS.jsonl")==g["matched_sha256"],"source mismatch")
ref={}
for i in range(6):
 p=F/"dev-reference"/f"worker{i}"; receipt=json.loads((p/"RECEIPT.json").read_text());raw=p/"RAW.tsv"
 need(sha(raw)==receipt["raw_sha256"],"reference receipt mismatch")
 for z in csv.DictReader(raw.open(),delimiter="\t"):
  if int(z["actual_nodes"])==200000 and int(z["depth"])>=2 and abs(int(z["score"]))<31872:
   need(int(z["position"]) not in ref,"duplicate reference")
   ref[int(z["position"])]=z
need(len(ref)==493,"unexpected reference count")
groups=collections.defaultdict(list)
for l in (A/"MATCHED-FRESH80K-ROWS.jsonl").open():
 r=json.loads(l)
 if r["split"]!="validation" or r["id"] not in ref:continue
 b=replay(r);t=stratum(r,b);deep=int(ref[r["id"]]["score"])
 clip=lambda x:max(-1000,min(1000,x))
 a=r["label20000"];c=r["label80000"]
 rec=dict(gid=r["game_id"],raw20=abs(a-deep),raw80=abs(c-deep),clip20=abs(clip(a)-clip(deep)),clip80=abs(clip(c)-clip(deep)),agree20=r["best20000"]==ref[r["id"]]["bestmove"],agree80=r["best80000"]==ref[r["id"]]["bestmove"],label_same_clipped=clip(a)==clip(c))
 tiers=["all","phase:"+r["phase"], "forcing_ge2:"+str(t["forcing_options_ge2"]), "passed_pawn:"+str(t["passed_pawn"]),
        "deep_abs_ge1000:"+str(abs(deep)>=1000), "label_pair_clip:"+str(abs(a)>1000 or abs(c)>1000)]
 for k in tiers:groups[k].append(rec)
need(len(groups["all"])==493,"reference membership mismatch")
def summarize(rs):
 n=len(rs);keys=("raw20","raw80","clip20","clip80")
 out=dict(n=n,games=len({r["gid"] for r in rs}),same_clipped_label=sum(r["label_same_clipped"] for r in rs),best_agree20=sum(r["agree20"] for r in rs),best_agree80=sum(r["agree80"] for r in rs))
 for k in keys:out[k+"_mae"]=sum(r[k] for r in rs)/n
 out["raw_delta"]=out["raw80_mae"]-out["raw20_mae"]
 out["clip_delta"]=out["clip80_mae"]-out["clip20_mae"]
 return out
print(json.dumps(dict(scope="descriptive only; correlated same-engine proxy on previously used DEV, no holdout or fit, no posthoc admission. No CIs or independent causal claims.",n=493,tiers={k:summarize(v)for k,v in sorted(groups.items())},training_authorized=False),sort_keys=True))
