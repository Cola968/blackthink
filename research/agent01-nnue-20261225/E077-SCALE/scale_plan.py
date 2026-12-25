"""E077 prospective fixed-compute data-scale cohort planner. No pack construction/training."""
import hashlib,json,math,sys,argparse
from pathlib import Path
from collections import defaultdict

BATCH=128;RATIO=4;FULL_EPOCHS=8;SEEDS=(79,83)
GEN13='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
INIT='864a4da005f1c06396519f22e6cbaa62f48cb6e0744cc6c6ab987c6ebc23893a'
TRAINER='9124618d4aef50fb2e74b1912df9ebd114775e4d8b9f0b0c3e5777fe6c6e9505'
ENGINE='d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b'
SALT="BT-E077-DATA-SCALE-FROZEN-v1"
def sha(p):
 with open(p,"rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,separators=(",",":"),sort_keys=True).encode()).hexdigest()
def key(kind,s):return hashlib.sha256((SALT+"|"+kind+"|"+str(s)).encode()).hexdigest()
def need(x,msg):
 if not x:raise ValueError(msg)
def issha(s):return isinstance(s,str)and len(s)==64 and all(c in '0123456789abcdef'for c in s)
def validate_contract(g,synthetic=False):
 # This is a new normalized receipt schema, not a translation of an earlier gate.
 need(g.get("schema")=="BT-E077-SCALE-INPUT-v1","new E077 receipt schema required")
 for k in ("fresh_only","full_history_replay_pass","labels_quality_pass","research_training_authorized","new_dev_frozen","new_test_frozen","new_independent_dev_reference_frozen","exclusions_checked_for_research_scope"):
  need(g.get(k) is True,"missing substantive gate: "+k)
 for k in ("production_approved","champion_approved","global_historical_clearance","protected_test_used"):
  need(g.get(k) is False,"forbidden scope: "+k)
 need(g.get("teacher_gen13_sha256")==GEN13 and g.get("teacher_nodes") in (20000,80000),"fixed own teacher required")
 need(g.get("teacher_nodes")==20000 or g.get("teacher_choice_predeclared_before_labels") is True,"alternate depth requires prior gate plan")
 need(g.get("synthetic_only") is synthetic,"synthetic/real scope mismatch")
 for k in ("source_gate_sha256","label_gate_sha256","new_test_receipt_sha256","new_dev_reference_receipt_sha256","rows_sha256"):
  need(issha(g.get(k)),"invalid receipt SHA: "+k)
def plan(rows,g,synthetic=False):
 validate_contract(g,synthetic)
 seen={k:set()for k in ("id","canonical_id","state_id")};games=defaultdict(set);splits=defaultdict(list)
 teacher=g["teacher_nodes"];game_idx={};index_game={};record_seen=set()
 for r in rows:
  s=r.get("split");need(s in ("train","validation","test"),"unknown split")
  for k in ("id","game_id","canonical_id","state_id"):
   need(isinstance(r.get(k),str)and r[k],"missing identity "+k)
  for k in seen:
   need(r[k] not in seen[k],"duplicate "+k);seen[k].add(r[k])
  need(r.get("fresh") is True and r.get("protected") is False,"not authorized new fresh row")
  if s!="test":
   need(r.get("actual_nodes")==teacher and r.get("label_exact") is True and r.get("teacher_gen13_sha256")==GEN13 and issha(r.get("record_sha256")),"wrong label/record provenance")
   idx=r.get("game_index");need(type(idx)is int and 0<=idx<2**32,"invalid game index")
   need(game_idx.setdefault(r["game_id"],idx)==idx and index_game.setdefault(idx,r["game_id"])==r["game_id"],"game index aliases identity")
   need(r["record_sha256"] not in record_seen,"duplicate record");record_seen.add(r["record_sha256"])
  else:
   need("record_sha256" not in r and "score" not in r,"test metadata only; no test labels")
  games[s].add(r["game_id"]);splits[s].append(r)
 need(all(not(games[a]&games[b])for a,b in (("train","validation"),("train","test"),("validation","test"))),"game leakage")
 n=len(splits["train"]);v=len(splits["validation"])
 tier="12k/3k" if n>=12000 and v>=3000 else "4k/1k" if n>=4000 and v>=1000 else None
 need(tier is not None,"insufficient eligible new train/dev")
 need(len(games["test"])>=64,"new independent test metadata must contain >=64 games")
 # One common frozen cohort for both seeds; deterministic game ordering independent of label values.
 groups=defaultdict(list)
 for r in splits["train"]:groups[r["game_id"]].append(r)
 ordered=sorted(groups,key=lambda s:key("game",s))
 for k in ordered:groups[k].sort(key=lambda r:key("row",r["id"]))
 # Full selected release divisible by 4 * batch; at most boundary-game trimming.
 # A small boundary game's unused rows are *not* included in complement.
 def prefix(keys,n):
  result=[];used=[]
  for k in keys:
   if len(result)==n:break
   used.append(k);result.extend(groups[k][:n-len(result)])
  return result,used
 # Never expand beyond tier target; larger approved source remains unused, held for a distinct experiment.
 target=12000 if tier=="12k/3k" else 4000
 large=min(n,target)//(RATIO*BATCH)*(RATIO*BATCH)
 while large>=RATIO*BATCH:
  small,small_games=prefix(ordered,large//RATIO)
  complement,additional_games=prefix(ordered[len(small_games):],large-len(small))
  if len(small)==large//RATIO and len(complement)==large-len(small):break
  large-=RATIO*BATCH
 need(large>=target*.8,"too much cohort trimming; stop rather than choose different salt")
 need(not(set(small_games)&set(additional_games)),"nested complement game leakage")
 full=small+complement
 # Preserve exact small order as prefix in full; trainer independent deterministic shuffle by seed.
 val=sorted(splits["validation"],key=lambda r:key("dev",r["id"]))
 test=sorted(splits["test"],key=lambda r:key("test",r["id"]))
 def collect(rows,records=True):
  z={"rows":len(rows),"games":len({r["game_id"]for r in rows}),"ordered_ids":[r["id"]for r in rows]}
  z["ordered_ids_sha256"]=digest(z["ordered_ids"])
  if records:
   z["ordered_record_sha256"]=[r["record_sha256"]for r in rows];z["ordered_record_list_sha256"]=digest(z["ordered_record_sha256"]);z["ordered_game_indices"]=[r["game_index"]for r in rows]
  return z
 small_pack=collect(small);large_pack=collect(full)
 steps=large//BATCH*FULL_EPOCHS
 need(steps==(len(small)//BATCH)*(FULL_EPOCHS*RATIO),"actual exposures mismatch")
 cadence=steps//4;need(cadence*4==steps,"invalid quarter cadence")
 return {"schema":"BT-E077-SCALE-PLAN-v1","synthetic_only":synthetic,"tier":tier,"source_rows":n,"excluded_train_rows":n-large,"teacher_gen13_sha256":GEN13,"teacher_nodes":teacher,"seeds":list(SEEDS),"batch":BATCH,"hidden":512,"arch":2,"bucket_scheme":1,"qat":True,"wdl_lambda":0,"lr":3e-5,"lr_final_ratio":.1,"weight_decay":0,"optimizer":"AdamW fresh moments in both arms","warmup_steps":0,"lr_plateau_patience":0,"early_stop_patience":0,"small_epochs":FULL_EPOCHS*RATIO,"large_epochs":FULL_EPOCHS,"steps":steps,"exposures":steps*BATCH,"checkpoint_cadence":cadence,"milestone_step":steps//2,"pack_policy":"no best, no EMA, no epoch model copies, fixed final only; retain rolling prev + full midpoint","trainer_sha256":TRAINER,"init_checkpoint_sha256":INIT,"gen13_original_sha256":GEN13,"engine_sha256":ENGINE,"cohort_salt":SALT,"small":small_pack,"large":large_pack,"common_dev":collect(val),"new_test_metadata":collect(test,False),"complement_games":len(additional_games),"production_approved":False,"champion_approved":False,"global_historical_clearance":False}
def main():
 a=argparse.ArgumentParser();a.add_argument("--rows",type=Path,required=True);a.add_argument("--gate",type=Path,required=True);a.add_argument("--expected-gate-sha",required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--synthetic",action="store_true");q=a.parse_args()
 need(sha(q.gate)==q.expected_gate_sha,"gate digest mismatch");g=json.loads(q.gate.read_text());need(sha(q.rows)==g["rows_sha256"],"rows digest mismatch")
 z=plan([json.loads(l)for l in q.rows.open()],g,q.synthetic);z["gate_sha256"]=q.expected_gate_sha;z["rows_sha256"]=g["rows_sha256"]
 with q.out.open("x")as f:json.dump(z,f,indent=2);f.write("\n")
if __name__=="__main__":main()
