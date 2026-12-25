from night_plan import *
import random
from run_night_train import verify_pack_meta,check_live
from tempfile import TemporaryDirectory
C=[]
def check(k,x):assert x,k;C.append(k)
def reject(k,fn):
 try:fn()
 except ValueError:C.append(k)
 else:raise AssertionError(k)
def gate(scope):
 z={"schema":"BT-NIGHT-H512-INPUT-v1","teacher_gen13_sha256":GEN13,"teacher_nodes":20000,"source_scope":scope,"source_run":scope+'-SYNTHETIC',"synthetic_only":True}
 for k in ("independent_source_release","full_history_replay_pass","labels_quality_pass","research_training_authorized","new_dev_frozen","new_test_frozen","new_independent_dev_reference_frozen","exclusions_checked_for_research_scope"):z[k]=True
 for k in ("production_approved","champion_approved","global_historical_clearance","protected_test_used"):z[k]=False
 for k in ("source_gate_sha256","label_gate_sha256","new_test_receipt_sha256","new_dev_reference_receipt_sha256","rows_sha256"):z[k]="a"*64
 return z
def fixture(g,train=12000,val=3000):
 r=[]
 for split,n,offset in (("train",train,0),("validation",val,100000),("test",64,200000)):
  for i in range(n):
   gid=offset+(i//4 if split!="test"else i);id=f"{split}:{i}"
   x=dict(id=id,game_id=f"game-{gid}",canonical_id="canonical-"+id,state_id="state-"+id,split=split,fresh=g["source_scope"]=="V3_NORMAL",protected=False,source_scope=g["source_scope"],source_run=g["source_run"],independently_released=True)
   if split!="test":x.update(game_index=gid,label_exact=True,actual_nodes=20000,teacher_gen13_sha256=GEN13,record_sha256=hashlib.sha256(id.encode()).hexdigest())
   r.append(x)
 return r
for scope in ("V3_NORMAL","E045_INDEPENDENT_SUBSET"):
 G=gate(scope);R=fixture(G);P=plan(R,G,True);other=list(R);random.Random(83).shuffle(other)
 check(scope+" deterministic full bytes",P==plan(other,G,True));check(scope+" fixed exposures",P["full"]["rows"]==11904 and P["steps"]==744 and P["exposures"]==95232);check(scope+" two seed common plan",P["seeds"]==[79,83] and P["common_dev"]["rows"]==3000)
 reject(scope+" synthetic cannot authorize real",lambda:plan(R,G,False))
G=gate("V3_NORMAL");R=fixture(G,10112,2500);P=plan(R,G,True);check("minimum full charge",P["full"]["rows"]==10112 and P["steps"]==632)
reject("insufficient train after floor",lambda:plan(fixture(G,10111,2500),G,True));reject("insufficient dev",lambda:plan(fixture(G,10112,2499),G,True))
for k,v in (("source_run","E077"),("independent_source_release",False),("global_historical_clearance",True),("labels_quality_pass",False),("new_test_frozen",False)):
 reject("gate reject "+k,lambda k=k,v=v:plan(R,{**G,k:v},True))
for k,v in (("source_scope","E045_INDEPENDENT_SUBSET"),("source_run","E077"),("independently_released",False),("fresh",False),("protected",True),("actual_nodes",19999),("canonical_id",R[1]["canonical_id"]),("record_sha256",R[1]["record_sha256"]),("game_index",999999)):
 reject("row reject "+k,lambda k=k,v=v:plan([{**R[0],k:v}]+R[1:],G,True))
reject("test score forbidden",lambda:plan(R[:-1]+[{**R[-1],"score":3}],G,True))
print(json.dumps({"scope":"synthetic-only plan; no project data, training, or export","passed":len(C),"checks":C},indent=2))
