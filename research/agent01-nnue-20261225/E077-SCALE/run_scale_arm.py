"""Future real E077 fixed-compute arm launcher. Fail closed without actual coordinator input gate + lease.
No self-created lease; no pack building or label generation. Not invoked by synthetic tests.
"""
from pathlib import Path
import argparse,json,datetime,sys,os
from scale_plan import sha,need,digest,validate_contract,GEN13,INIT,TRAINER,ENGINE,BATCH,SEEDS
UTC=datetime.timezone.utc
def parse_json(p):return json.loads(Path(p).read_text())
def now():return datetime.datetime.now(UTC)
def check_live(lease,path,expected):
 need(sha(path)==expected,"lease changed")
 need(now()<datetime.datetime.fromisoformat(lease["expires_utc"].replace("Z","+00:00")),"compute lease expired")
def verify_pack_meta(path,expected,dev,g,plan_sha,pack_sha):
 p=Path(path);need(sha(p/"manifest.json")==pack_sha,"pack manifest hash mismatch");m=parse_json(p/"manifest.json")
 required={"format":"BTDATA1","record_bytes":32,"research_only":True,"production_gate_approved":False,"champion_approved":False,"isolated_fresh_E077":True,"plan_sha256":plan_sha,"teacher_gen13_sha256":GEN13,"teacher_nodes":g["teacher_nodes"],"rows":{"train":expected["rows"],"validation":dev["rows"]}}
 need(all(m.get(k)==v for k,v in required.items()),"pack scope mismatch")
 import hashlib
 for split,c in (("train",expected),("validation",dev)):
  records=[];game_indices=[]
  for f in m["files"]:
   if f["split"]!=split:continue
   name=f["file"];need(Path(name).name==name and name.startswith(split+"-"),"invalid shard path")
   q=p/name;need(sha(q)==f["sha256"],"shard hash mismatch")
   with q.open("rb")as fd:
    for _ in range(f["rows"]):
     b=fd.read(32);need(len(b)==32,"short record");records.append(hashlib.sha256(b).hexdigest());game_indices.append(int.from_bytes(b[28:32],"little"))
    need(not fd.read(1),"unexpected shard tail")
  need(records==c["ordered_record_sha256"] and digest(records)==c["ordered_record_list_sha256"]and game_indices==c["ordered_game_indices"],"frozen record/identity order differs")
 return m
def main():
 a=argparse.ArgumentParser()
 for k in ("plan","gate","rows","source-gate","label-gate","test-receipt","dev-reference-receipt","lease","small-pack","large-pack","trainer","init","gen13","engine","out","shared-lock"):
  a.add_argument("--"+k,type=Path,required=True)
 a.add_argument("--lease-sha",required=True);a.add_argument("--seed",type=int,choices=SEEDS,required=True);a.add_argument("--arm",choices=("small","large"),required=True);q=a.parse_args()
 L=parse_json(q.lease);check_live(L,q.lease,q.lease_sha)
 G=parse_json(q.gate);validate_contract(G,False);P=parse_json(q.plan)
 need(sha(q.gate)==P.get("gate_sha256") and sha(q.rows)==G["rows_sha256"]==P.get("rows_sha256"),"gate/rows not bound")
 # Reconstruct deterministic frozen plan before pack validation. No output written here.
 from scale_plan import plan
 P0=plan([json.loads(l)for l in q.rows.open()],G,False)
 need({k:v for k,v in P.items()if k not in ("gate_sha256","rows_sha256")}==P0,"mutated plan")
 for path,k in ((q.source_gate,"source_gate_sha256"),(q.label_gate,"label_gate_sha256"),(q.test_receipt,"new_test_receipt_sha256"),(q.dev_reference_receipt,"new_dev_reference_receipt_sha256")):
  need(sha(path)==G[k],"substantive receipt hash mismatch")
 required={"schema":"BT-E077-SCALE-LEASE-v1","agent_id":"BT-AG01","coordinator":"Ram Dotman","research_training_authorized":True,"production_approved":False,"champion_approved":False,"budget_eur":0,"local_only":True,"seed":q.seed,"arm":q.arm,"threads":1,"steps":P["steps"],"plan_sha256":sha(q.plan),"gate_sha256":sha(q.gate),"out":str(q.out.resolve()),"shared_lock":str(q.shared_lock.resolve())}
 need(all(L.get(k)==v for k,v in required.items())and L.get("run_id") and L.get("machine_lease_id"),"coordinator lease not bound to exact arm")
 need(P["trainer_sha256"]==TRAINER==sha(q.trainer)and P["init_checkpoint_sha256"]==INIT==sha(q.init)and P["gen13_original_sha256"]==GEN13==sha(q.gen13)and P["engine_sha256"]==ENGINE==sha(q.engine),"source or initialization mismatch")
 # Both arms already verified under exact same plan; each record includes label and game index.
 for arm,path in (("small",q.small_pack),("large",q.large_pack)):
  verify_pack_meta(path,P[arm],P["common_dev"],G,sha(q.plan),L["pack_manifest_sha256"][arm])
 need(P["large"]["ordered_record_sha256"][:P["small"]["rows"]]==P["small"]["ordered_record_sha256"],"small not exact prefix")
 # Actual process lease only. Import pinned original trainer and checked storage controller.
 sys.path.insert(0,str(q.trainer.resolve().parent));import nnue_train as nt,nnue_pack as pk
 need(Path(nt.__file__).resolve()==q.trainer.resolve(),"wrong trainer import")
 for arm,path in (("small",q.small_pack),("large",q.large_pack)):need(pk.verify_pack(path)["rows"]=={"train":P[arm]["rows"],"validation":P["common_dev"]["rows"]},"pack validation failed")
 sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"e077-storage-guard"))
 from checkpoint_store import Store
 from torch_adapter import save_full_state
 import torch
 torch.set_num_threads(1);torch.set_num_interop_threads(1)
 # Bound caps deliberately need explicit coordinator sizing; no hidden best/model-only copies.
 cap=L["checkpoint_cap_bytes"];need(type(cap)is int and 40*1024**2<=cap<=96*1024**2,"invalid H512 checkpoint cap")
 extra=L["other_reserved_bytes"];need(type(extra)is int and extra>=8*1024**2,"missing logs/archive reserve")
 need(L["export_cap_bytes"]>=7*1024**2,"export reserve insufficient")
 q.out.mkdir(exist_ok=True,parents=False)
 st=Store(q.out,q.shared_lock,cap,(P["milestone_step"],),dataforge_active=L.get("dataforge_active"),export_cap=L["export_cap_bytes"],other_reserved_bytes=extra)
 with st.locked():st.recover_pending();st.preflight()
 cfgfile=q.out/"config.json";current=q.out/"checkpoint.pt"
 pack=q.small_pack if q.arm=="small"else q.large_pack
 expected_cfg={"hidden":512,"seed":q.seed,"batch":128,"epochs":P[q.arm+"_epochs"],"lr":3e-5,"lr_final_ratio":.1,"weight_decay":0.0,"lambda":0.0,"qat":True,"bucket_scheme":1,"init_checkpoint_sha256":INIT,"pack_manifest_sha256":sha(pack/"manifest.json"),"train_shard_limit":0,"arch":"BT-A2","device_type":"cpu","torch":str(torch.__version__)}
 if cfgfile.exists():need(parse_json(cfgfile)==expected_cfg,"existing recipe config mismatch")

 if current.exists():
  def resume_check(p):
   x=torch.load(p,map_location="cpu",weights_only=True);need(x["config"]==expected_cfg==parse_json(cfgfile)and 0<x["step"]<=P["steps"] and "optimizer"in x,"invalid resume")
   return x
  selected,resumed_state=st.resume(resume_check);need(selected==current.resolve(),"corrupt current; preserve prior, manual verified recovery needed")
 elif (q.out/"checkpoint.prev.pt").exists():raise ValueError("prior without current requires verified recovery")
 last_saved=-1
 if current.exists():
  last_saved=resumed_state["step"]
  milestone=q.out/f'milestone-{P["milestone_step"]}.pt'
  if last_saved==P["milestone_step"] and not milestone.exists():save_full_state(st,resumed_state,expected_cfg,lambda n:0<n<=P["steps"],slot=milestone.name)
  if last_saved>P["milestone_step"]:need(milestone.exists(),"missing immutable milestone; stop")
  del resumed_state
 old_lr=nt.lr_scaled
 def checked_lr(*args,**kw):
  check_live(L,q.lease,q.lease_sha);return old_lr(*args,**kw)
 nt.lr_scaled=checked_lr
 def guarded_save(obj,path):
  nonlocal last_saved
  need(Path(path).resolve()==current.resolve(),"unplanned model-only/extra save prohibited")
  step=obj["step"];check_live(L,q.lease,q.lease_sha)
  if step!=P["steps"] and step%P["checkpoint_cadence"]:return
  if step<=last_saved:return
  receipt=save_full_state(st,obj,expected_cfg,lambda n:0<n<=P["steps"])
  if step==P["milestone_step"]:
   milestone=q.out/f"milestone-{step}.pt"
   if not milestone.exists():save_full_state(st,obj,expected_cfg,lambda n:0<n<=P["steps"],slot=milestone.name)
  last_saved=step
  with (q.out/"guard-receipts.jsonl").open("a")as f:f.write(json.dumps({"step":step,"run_id":L["run_id"],**receipt})+"\n")
 nt.atomic_save=guarded_save
 pack=q.small_pack if q.arm=="small"else q.large_pack
 sys.argv=[str(q.trainer),"--pack",str(pack),"--out",str(q.out),"--arch","2","--bucket-scheme","1","--hidden","512","--epochs",str(P[q.arm+"_epochs"]),"--batch",str(BATCH),"--lr","3e-5","--lr-final-ratio",".1","--weight-decay","0","--wdl-lambda","0","--seed",str(q.seed),"--device","cpu","--threads","1","--qat","--init-checkpoint",str(q.init),"--checkpoint-every",str(P["checkpoint_cadence"]),"--log-every",str(P["checkpoint_cadence"]),"--stop-after-steps",str(P["steps"])]
 nt.main()
 final=torch.load(current,map_location="cpu",weights_only=True);need(final["step"]==P["steps"] and final["config"]==expected_cfg,"incomplete real arm; no export")
 print(json.dumps({"run_id":L["run_id"],"steps":final["step"],"exposures":final["step"]*BATCH,"final_sha256":sha(current),"scope":"research only; separate actual BNN Q3 validation/export pending"}))
if __name__=="__main__":main()
