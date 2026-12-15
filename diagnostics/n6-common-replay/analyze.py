import csv,json,pathlib,statistics,collections
P=pathlib.Path(__file__).parent
def read(p):return list(csv.DictReader(p.open(),delimiter="\t"))
def jl(p):return {x["idx"]:x for x in map(json.loads,p.read_text().splitlines())}
j1=jl(P/"sf11-1m.jsonl"); j5=jl(P/"sf11-5m.jsonl")
rows=[];cases=[]
for i,x in sorted(j1.items()):
 y=j5.get(i)
 r=[]
 for m in set(x["results"])|set(y["results"] if y else []):
  scores=[]
  for z in (x,y):
   sr=z["results"].get(m) if z else None
   scores.append({"cp":sr["cp"],"loss":max(0,z["reference"]["cp"]-sr["cp"]),"gross":z["reference"]["cp"]>=-150 and z["reference"]["cp"]-sr["cp"]>=150} if sr else None)
  r.append({"move":m,"old":m in (x["old256"],x["old512"]),"new":x["moves"].get(m)=="candidate","1m":scores[0],"5m":scores[1]})
 cases.append({"idx":i,"ref1m":x["reference"]["bestmove"],"ref5m":y["reference"]["bestmove"] if y else None,"moves":sorted(r,key=lambda z:z["move"])})
for net in ("h256","h512"):
 results=read(P/(net+".tsv"));events=read(P/(net+"-events.tsv"))
 lookup={(int(r["idx"]),r["arm"],int(r["budget"])):r for r in results}
 for i in sorted(j1):
  b=lookup.get((i,"base",25000));n=lookup.get((i,"no_trace",25000))
  if not b or not n:continue
  assert all(b[k]==n[k] for k in ("best","depth","score","nodes"))
  d=int(b["depth"]);target=b["target"]
  ee=[e for e in events if int(e["idx"])==i and e["arm"]=="base" and e["budget"]=="25000" and int(e["depth"])==d]
  attempts=[]
  for e in ee:
   if not attempts or e["rank"]=="1":attempts.append([])
   attempts[-1].append(e)
  final_attempt=attempts[-1] if attempts else []
  ev=next((e for e in final_attempt if e["move"]==target),None)
  forced=lookup.get((i,"forced_target",2000000));old=lookup.get((i,"forced_old",2000000))
  diff=int(forced["score"])-int(old["score"]) if forced and old and int(forced["depth"])==d==int(old["depth"]) else None
  def mv(arm,budget):return lookup.get((i,arm,budget),{}).get("best")
  row={"net":net,"idx":i,"target":target,"base":b["best"],"depth":d,"target_event":{k:int(ev[k]) for k in ("rank","r","alpha","beta","first","final","first_nodes","nodes","confirm","pv","stopped")} if ev else None,
       "forced_target_score":int(forced["score"]) if forced else None,"forced_old_score":int(old["score"]) if old else None,"forced_delta_same_depth":diff,
       "100k":mv("base",100000),"500k":mv("base",500000),"2m":mv("base",2000000),"oracle_first":mv("oracle_first",25000),"oracle_nolmr":mv("oracle_nolmr",25000)}
  rows.append(row)
(P/"summary.json").write_text(json.dumps({"judge":cases,"root":rows},indent=2)+"\n")
for r in rows:
 e=r["target_event"]
 print(r["net"],r["idx"],r["target"],r["base"],"d"+str(r["depth"]),f"rank {e['rank']} r{e['r']} {e['first']} vs alpha {e['alpha']} ({e['nodes']} nodes)" if e else "unvisited","forced delta",r["forced_delta_same_depth"],"oracle",r["oracle_first"],r["oracle_nolmr"],"500k",r["500k"])
print("\nSF11 replication:")
for c in cases:
 old=[(r["move"],r["1m"],r["5m"]) for r in c["moves"] if r["old"]]
 rescue=[r["move"] for r in c["moves"] if not r["old"] and r["1m"] and r["5m"] and not r["1m"]["gross"] and not r["5m"]["gross"]]
 print(c["idx"],"refs",c["ref1m"],c["ref5m"],"old",[(m,a["loss"] if a else None,b["loss"] if b else None) for m,a,b in old],"nongross alternatives both",rescue)
