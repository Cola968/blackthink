"""Actual standalone synthetic H16 BTNN-format/engine-parity smoke. No training or project weights."""
import sys,tempfile,json,hashlib,random,subprocess,shutil
from pathlib import Path
import numpy as np,torch,chess
from bnn_adapter import *
ROOT=Path.cwd();T=ROOT/"gen17-pipeline-audit-20261225/tools"
nt,ex,pk=load_tools(T/"nnue_train.py",T/"nnue_export.py",T/"nnue_pack.py")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"e077-storage-guard"))
from checkpoint_store import Store,StorageError
from torch_adapter import save_full_state
torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
ENGINE_PATH=ROOT/"compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink"
C=[]
def check(k,x):assert x,k;C.append(k)
def reject(k,fn):
 try:fn()
 except (ValueError,RuntimeError,StorageError):C.append(k)
 else:raise AssertionError(k)
g=torch.Generator().manual_seed(49721);net=nt.BTNet(16,177,qat=True,arch=2,scheme=1)
with torch.no_grad():
 net.ft.weight.copy_(torch.randint(-40,41,net.ft.weight.shape,generator=g).float()/255);net.ft.weight[-1].zero_()
 net.b0.copy_(torch.randint(10,140,net.b0.shape,generator=g).float()/255)
 net.w1.copy_(torch.randint(-40,41,net.w1.shape,generator=g).float()/64)
 net.b1.copy_(torch.arange(8).float()/20)
opt=torch.optim.AdamW(net.parameters(),lr=3e-5)
cfg={"arch":"BT-A2","bucket_scheme":1,"qat":True,"hidden":16,"seed":177,"pack_manifest_sha256":hashlib.sha256(b"synthetic-fixture-not-a-project-pack").hexdigest(),"scope":"synthetic-only, constructed tensors, zero training updates"}
s={"model":net.state_dict(),"optimizer":opt.state_dict(),"step":0,"config":cfg}
r=random.Random(312);fens=[];rows=[]
for i in range(16):
 b=chess.Board()
 for j in range(4+3*i):
  legal=sorted(b.legal_moves,key=lambda m:m.uci())
  if not legal:break
  b.push(r.choice(legal))
 assert b.is_valid()and not b.is_game_over();fens.append({"id":f"synthetic-{i}","fen":b.fen(en_passant="fen")});rows.append(pk.pack_board(b,i*11-82,pk.WDL_UNKNOWN,i))
val=np.frombuffer(b"".join(rows),dtype=np.uint8).copy().reshape(16,32);ids=[r["id"]for r in fens]
with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent,prefix="synthetic-bnn-")as tmp:
 d=Path(tmp);run=d/"run";run.mkdir();st=Store(run,d/"lock",2*1024**2,dataforge_active=None,export_cap=256*1024,other_reserved_bytes=1024**2)
 state_receipt=save_full_state(st,s,cfg,lambda step:step==0)
 original=sha(run/"checkpoint.pt")
 bad=list(fens);bad[0]=dict(fens[1],id=fens[0]["id"])
 reject("duplicate/mismatched frozen FEN blocks publication",lambda:export_verified(st,cfg,0,val,bad,ENGINE_PATH,nt,ex,pk,True,ids))
 check("failed verifier preserves full checkpoint and no final",sha(run/"checkpoint.pt")==original and not(run/"final-research.bnn").exists())
 bad=list(fens);bad[0]=dict(fens[0],id="wrong")
 reject("wrong dev ID/order blocks publication",lambda:export_verified(st,cfg,0,val,bad,ENGINE_PATH,nt,ex,pk,True,ids))
 reject("synthetic tensors cannot claim real export",lambda:export_verified(st,cfg,0,val,fens,ENGINE_PATH,nt,ex,pk,False,ids))
 reject("fixed final hash mismatch blocks publish",lambda:export_verified(st,cfg,0,val,fens,ENGINE_PATH,nt,ex,pk,True,ids,expected_checkpoint_sha="0"*64))
 report=export_verified(st,cfg,0,val,fens,ENGINE_PATH,nt,ex,pk,True,ids,expected_checkpoint_sha=original);final=run/"final-research.bnn"
 check("actual synthetic format Q3 and 16/16 C++ parity",report["q3_gates"]["Q3_FID_max_abs_cp_le_1.1"]and report["engine_cross_check"]=={"positions":16,"mismatches":0,"loaded_hidden":16})
 check("nonconstant engine evaluation fixture",report["engine_cp_distinct"]>=8)
 q=ex.quantise(s["model"],scheme=1);q.provenance=bytes.fromhex(cfg["pack_manifest_sha256"])
 ref=d/"original-writer.bnn";dig=ex.write_btnn(q,ref)
 check("stream adapter exact original pinned serializer bytes",ref.read_bytes()==final.read_bytes()and dig==report["checksum"])
 check("whole BNN SHA exact",sha(final)==report["file_sha256"])
 # Negative integrity: copy only synthetic payload and corrupt a byte.
 corrupted=d/"corrupt.bnn";b=bytearray(final.read_bytes());b[-1]^=1;corrupted.write_bytes(b)
 reject("independent Python checksum rejects tamper",lambda:ex.read_btnn(corrupted))
 with tempfile.TemporaryDirectory(dir=d)as z:
  binary=isolated_engine_copy(ENGINE_PATH,Path(z)/"engine")
  reject("actual C++ explicit loader rejects tamper",lambda:explicit_engine_parity(binary,corrupted,[r["fen"]for r in fens],[ex.ref_cp_fen(q,r["fen"])for r in fens],16))
 check("failed corrupt test did not alter sealed artifact",sha(final)==report["file_sha256"]and sha(run/"checkpoint.pt")==original)
 reject("immutable BNN prevents second publication",lambda:export_verified(st,cfg,0,val,fens,ENGINE_PATH,nt,ex,pk,True,ids))
 result={"run_id":"DOT-E077-AG01-BNN-SYNTHETIC-20261225T2004Z","scope":"actual constructed H16 synthetic BTNN serialization + original C++ binary parity, 0 training updates, no project weights. No playable Blackthink candidate or Elo claim.","checks":C,"passed":len(C),"total":len(C),"report":report,"actual_synthetic_bnn_bytes":final.stat().st_size,"checkpoint_receipt":state_receipt,"max_local_test_file_bytes":sum(x.stat().st_size for x in d.rglob("*")if x.is_file()),"original_exporter_sha256":EXPORTER,"engine_sha256":ENGINE}
 print(json.dumps(result,indent=2))
