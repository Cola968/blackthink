"""Real E077 export launcher (not exercised with project model; exact synthetic adapter runtime separately verified).
Requires new coordinator-issued export lease and exact admitted source/label/plan/fixed-final checkpoint.
"""
from pathlib import Path
import argparse,sys,json,datetime,os,tempfile
from night_plan import sha,need,validate_contract,plan,GEN13,INIT,TRAINER,ENGINE,BATCH,SEEDS
sys.path.insert(0,str(next(d for d in (Path(__file__).resolve().parents[1]/"e077-data-scale", Path(__file__).resolve().parents[1]/"E077-SCALE") if d.is_dir())))
from bnn_adapter import load_tools,export_verified,EXPORTER,PACKER
from run_night_train import check_live,verify_pack_meta
def read(p):return json.loads(Path(p).read_text())
def main():
 a=argparse.ArgumentParser()
 for k in ("plan","gate","rows","source-gate","label-gate","test-receipt","dev-reference-receipt","lease","pack","fens","trainer","exporter","packer","engine","init","gen13","run","shared-lock"):
  a.add_argument("--"+k,type=Path,required=True)
 a.add_argument("--lease-sha",required=True);a.add_argument("--seed",type=int,choices=SEEDS,required=True);q=a.parse_args()
 L=read(q.lease);check=lambda:check_live(L,q.lease,q.lease_sha);check()
 # All permission and content checks precede any Torch/model/pack access.
 required={"schema":"BT-NIGHT-H512-EXPORT-LEASE-v1","agent_id":"BT-AG01","coordinator":"Ram Dotman","research_export_authorized":True,"production_approved":False,"champion_approved":False,"budget_eur":0,"local_only":True,"seed":q.seed,"arm":"full","threads":1,"plan_sha256":sha(q.plan),"gate_sha256":sha(q.gate),"out":str(q.run.resolve()),"shared_lock":str(q.shared_lock.resolve()),"fens_sha256":sha(q.fens),"pack_manifest_sha256":sha(q.pack/"manifest.json"),"exporter_sha256":EXPORTER,"packer_sha256":PACKER,"engine_sha256":ENGINE,"checkpoint_sha256":sha(q.run/"checkpoint.pt")}
 need(all(L.get(k)==v for k,v in required.items())and L.get("run_id") and L.get("machine_lease_id"),"coordinator export lease mismatch")
 G=read(q.gate);validate_contract(G,False);P=read(q.plan);need(P["gate_sha256"]==sha(q.gate)and P["rows_sha256"]==G["rows_sha256"]==sha(q.rows),"input gate/rows mismatch")
 need({k:v for k,v in P.items()if k not in("gate_sha256","rows_sha256")}==plan([json.loads(l)for l in q.rows.open()],G,False),"plan mutated")
 for path,k in ((q.source_gate,"source_gate_sha256"),(q.label_gate,"label_gate_sha256"),(q.test_receipt,"new_test_receipt_sha256"),(q.dev_reference_receipt,"new_dev_reference_receipt_sha256")):
  need(sha(path)==G[k],"substantive receipt mismatch")
 need(sha(q.init)==INIT and sha(q.gen13)==GEN13 and sha(q.engine)==ENGINE and L["steps"]==P["steps"],"source/final step mismatch")
 check()
 verify_pack_meta(q.pack,P["full"],P["common_dev"],G,sha(q.plan),L["pack_manifest_sha256"])
 nt,ex,pk=load_tools(q.trainer,q.exporter,q.packer)
 import torch
 torch.set_num_threads(1);torch.set_num_interop_threads(1)
 need(pk.verify_pack(q.pack)["rows"]=={"train":P["full"]["rows"],"validation":P["common_dev"]["rows"]},"pack verify mismatch")
 val=nt.load_split(q.pack,"validation");need(len(val)==P["common_dev"]["rows"],"common dev count differs")
 cfg={"hidden":512,"seed":q.seed,"batch":128,"epochs":P["full_epochs"],"lr":3e-5,"lr_final_ratio":.1,"weight_decay":0.0,"lambda":0.0,"qat":True,"bucket_scheme":1,"init_checkpoint_sha256":INIT,"pack_manifest_sha256":sha(q.pack/"manifest.json"),"train_shard_limit":0,"arch":"BT-A2","device_type":"cpu","torch":str(torch.__version__)}
 need(read(q.run/"config.json")==cfg,"fixed final config differs")
 need((q.run/f'milestone-{P["milestone_step"]}.pt').is_file(),"required checkpoint milestone absent")
 fens=read(q.fens);need(isinstance(fens,list),"invalid FEN proof receipt")
 sys.path.insert(0,str(next(d for d in (Path(__file__).resolve().parents[1]/"e077-storage-guard", Path(__file__).resolve().parents[1]/"E077-STORAGE") if d.is_dir())))
 from checkpoint_store import Store
 cap=L["checkpoint_cap_bytes"];need(type(cap)is int and 40*1024**2<=cap<=96*1024**2,"invalid checkpoint cap")
 extra=L["other_reserved_bytes"];need(type(extra)is int and extra>=8*1024**2,"invalid log/engine/backup reserve")
 expcap=L["export_cap_bytes"];need(type(expcap)is int and 7*1024**2<=expcap<=16*1024**2,"invalid bounded H512 export cap")
 st=Store(q.run,q.shared_lock,cap,(P["milestone_step"],),dataforge_active=L.get("dataforge_active"),export_cap=expcap,other_reserved_bytes=extra)
 check();report_path=q.run/"FINAL-EXPORT-RECEIPT.json";need(not report_path.exists(),"prior report exists; do not overwrite")
 result=export_verified(st,cfg,P["steps"],val,fens,q.engine,nt,ex,pk,False,P["common_dev"]["ordered_ids"],check,L["checkpoint_sha256"])
 need(result["checkpoint_sha256"]==L["checkpoint_sha256"],"fixed final hash mismatch after export")
 result.update(run_id=L["run_id"],seed=q.seed,arm="full",exporter_sha256=EXPORTER,engine_sha256=ENGINE,plan_sha256=sha(q.plan),scope="RESEARCH ONLY fixed final H512; BNN gate passed, no playing-strength claim")
 with report_path.open("x")as f:json.dump(result,f,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
 print(json.dumps(result,indent=2))
if __name__=="__main__":main()
