from scale_plan import *
import random,copy,tempfile,subprocess
from pathlib import Path
C=[]
def check(k,x):assert x,k;C.append(k)
def reject(k,fn):
 try:fn()
 except ValueError:C.append(k)
 else:raise AssertionError(k)
def gate():
 z={"schema":"BT-E077-SCALE-INPUT-v1","teacher_gen13_sha256":GEN13,"teacher_nodes":20000,"synthetic_only":True}
 for k in ("fresh_only","full_history_replay_pass","labels_quality_pass","research_training_authorized","new_dev_frozen","new_test_frozen","new_independent_dev_reference_frozen","exclusions_checked_for_research_scope"):z[k]=True
 for k in ("production_approved","champion_approved","global_historical_clearance","protected_test_used"):z[k]=False
 for k in ("source_gate_sha256","label_gate_sha256","new_test_receipt_sha256","new_dev_reference_receipt_sha256","rows_sha256"):z[k]="a"*64
 return z
def fixture(train,val):
 rows=[]
 for split,n,offset in (("train",train,0),("validation",val,100000),("test",64,200000)):
  for i in range(n):
   gid=offset+(i//7 if split!="test"else i);id=f"{split}:{i}"
   r=dict(id=id,game_id=f"game-{gid}",canonical_id="canonical-"+id,state_id="state-"+id,split=split,fresh=True,protected=False)
   if split!="test":r.update(game_index=gid,label_exact=True,actual_nodes=20000,teacher_gen13_sha256=GEN13,record_sha256=hashlib.sha256(id.encode()).hexdigest())
   rows.append(r)
 return rows
res=[]
for train,val in ((4000,1000),(12000,3000)):
 R=fixture(train,val);G=gate();P=plan(R,G,True);other=list(R);random.Random(83).shuffle(other)
 check(f"{train} deterministic independent input order",P==plan(other,G,True))
 a,b=P["small"],P["large"]
 check(f"{train} exact nested IDs and bytes",b["ordered_ids"][:a["rows"]]==a["ordered_ids"]and b["ordered_record_sha256"][:a["rows"]]==a["ordered_record_sha256"])
 check(f"{train} exact ratio",b["rows"]==4*a["rows"]and a["rows"]%BATCH==0)
 m={r["id"]:r["game_id"]for r in R};g0={m[i]for i in a["ordered_ids"]};g1={m[i]for i in b["ordered_ids"][a["rows"]:]}
 check(f"{train} game-disjoint extension",not(g0&g1))
 check(f"{train} no test training labels","ordered_record_sha256"not in P["new_test_metadata"])
 check(f"{train} equal actual steps and exposures",a["rows"]//BATCH*P["small_epochs"]==b["rows"]//BATCH*P["large_epochs"]==P["steps"] and P["steps"]*BATCH==P["exposures"])
 def lr(step,total):return 3e-5*(.1+.9*.5*(1+math.cos(math.pi*step/total)))
 steps_a=a["rows"]//BATCH*P["small_epochs"];steps_b=b["rows"]//BATCH*P["large_epochs"]
 check(f"{train} stepwise LR schedule exact",[lr(i,steps_a)for i in range(steps_a)]==[lr(i,steps_b)for i in range(steps_b)])
 check(f"{train} balanced same frozen common dev/test for both seeds",P["common_dev"]["rows"]==val and P["new_test_metadata"]["rows"]==64 and P["seeds"]==[79,83])
 res.append(dict(tier=P["tier"],available_train=train,common_dev=val,small=a["rows"],large=b["rows"],small_epochs=P["small_epochs"],large_epochs=P["large_epochs"],steps=P["steps"],actual_exposures=P["exposures"],checkpoints=P["checkpoint_cadence"],midpoint=P["milestone_step"],discarded_train=P["excluded_train_rows"]))
R=fixture(4000,1000);G=gate()
reject("synthetic receipt cannot authorize real",lambda:plan(R,G,False))
for field,value in (("labels_quality_pass",False),("research_training_authorized",False),("full_history_replay_pass",False),("new_independent_dev_reference_frozen",False),("global_historical_clearance",True),("protected_test_used",True),("teacher_nodes",80000)):
 g=dict(G);g[field]=value;reject("gate reject "+field,lambda:plan(R,g,True))
for k,v in (("protected",True),("fresh",False),("actual_nodes",19999),("record_sha256",R[1]["record_sha256"]),("canonical_id",R[1]["canonical_id"]),("state_id",R[1]["state_id"]),("game_index",99999),("teacher_gen13_sha256","b"*64)):
 x=dict(R[0]);x[k]=v;reject("row reject "+k,lambda:plan([x]+R[1:],G,True))
x=dict(R[-1]);x["game_id"]=R[0]["game_id"];reject("new test game leaks to train",lambda:plan(R[:-1]+[x],G,True))
x=dict(R[-1]);x["score"]=3;reject("test label not read",lambda:plan(R[:-1]+[x],G,True))
reject("insufficient tier stops",lambda:plan(fixture(3999,1000),G,True))
reject("insufficient new test games",lambda:plan(R[:-1],G,True))
# Exercise actual metadata verifier with non-chess synthetic 32-byte dummy rows,
# not a valid engine pack and never sent to real trainer.
from run_scale_arm import verify_pack_meta,check_live
with tempfile.TemporaryDirectory()as d:
 p=Path(d);trainbytes=bytes(28)+(7).to_bytes(4,"little");devbytes=bytes(28)+(8).to_bytes(4,"little")
 for split,b in (("train",trainbytes),("validation",devbytes)):(p/f"{split}-000.btd").write_bytes(b)
 c=lambda b:{"rows":1,"ordered_record_sha256":[hashlib.sha256(b).hexdigest()],"ordered_record_list_sha256":digest([hashlib.sha256(b).hexdigest()]),"ordered_game_indices":[int.from_bytes(b[28:32],"little")]}
 expected=c(trainbytes);dev=c(devbytes)
 m={"format":"BTDATA1","record_bytes":32,"research_only":True,"production_gate_approved":False,"champion_approved":False,"isolated_fresh_E077":True,"plan_sha256":"a"*64,"teacher_gen13_sha256":GEN13,"teacher_nodes":20000,"rows":{"train":1,"validation":1},"files":[{"file":f"{x}-000.btd","split":x,"rows":1,"sha256":sha(p/f"{x}-000.btd")}for x in ("train","validation")]}
 (p/"manifest.json").write_text(json.dumps(m));mh=sha(p/"manifest.json")
 check("byte-level synthetic record identity verifier",verify_pack_meta(p,expected,dev,G,"a"*64,mh)==m)
 bad=dict(expected);bad["ordered_game_indices"]=[999]
 reject("actual record game-index mismatch",lambda:verify_pack_meta(p,bad,dev,G,"a"*64,mh))
 (p/"train-000.btd").write_bytes(trainbytes[:-1]+b"x")
 reject("actual record-byte mutation",lambda:verify_pack_meta(p,expected,dev,G,"a"*64,mh))
 f=p/"expired-synthetic.json";L={"expires_utc":"2000-01-01T00:00:00Z"};f.write_text(json.dumps(L))
 reject("expired lease before training",lambda:check_live(L,f,sha(f)))
print(json.dumps({"run_id":"DOT-E077-AG01-SCALE-SYNTHETIC-20261225","scope":"synthetic metadata only; no project pack/training/weights/read of protected tests","checks":C,"passed":len(C),"total":len(C),"tiers":res},indent=2))
