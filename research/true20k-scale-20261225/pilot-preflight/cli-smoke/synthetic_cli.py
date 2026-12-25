"""Only fabricated software-test fixtures, no project games/labels/initial weights. CLI CPU + resume + export."""
import pathlib,sys,hashlib,json,random,subprocess,os,time
P=pathlib.Path(__file__).resolve().parent;B=P.parents[2];tools=B/'gen17-pipeline-audit-20261225/tools'
sys.path[:0]=[str(tools),str(B/'bt-feature-audit/h512-ab-match')];import chess,nnue_pack as pk,torch
from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
r=random.Random(43781260);seen=set();pack=P/'synthetic-pack';pack.mkdir();files=[];check=[];g=0
for split,num in [('train',128),('validation',64)]:
 data=[]
 while len(data)<num:
  b=chess.Board()
  for i in range(r.randint(12,40)):
   legal=list(b.legal_moves)
   if not legal:break
   b.push(r.choice(legal))
  k=digest(b)
  if b.is_game_over()or k in seen:continue
  seen.add(k);g+=1
  data.append(pk.pack_board(b,r.randint(-300,300),pk.wdl_of(None),g))
  if split=='validation' and len(check)<16:check.append(b.fen(en_passant='fen'))
 f=pack/f'{split}-000.btd';f.write_bytes(b''.join(data));files.append(dict(file=f.name,split=split,rows=num,sha256=sha(f)))
manifest=dict(schema=pk.SCHEMA,format='BTDATA1',record_bytes=32,label_source='own',dedup='network',rows={'train':128,'validation':64},files=files,synthetic_only=True,not_project_data=True)
(pack/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(pk.verify_pack(pack),flush=True)
(P/'synthetic-check-fens.txt').write_text('\n'.join(check)+'\n')
run=P/'synthetic-run';cmd=[sys.executable,str(tools/'nnue_train.py'),'--pack',str(pack),'--out',str(run),'--arch','2','--bucket-scheme','1','--hidden','512','--epochs','1','--batch','64','--lr','1e-5','--lr-final-ratio','.1','--wdl-lambda','0','--seed','79','--device','cpu','--threads','4','--qat','--save-best','--checkpoint-every','1','--save-every-epoch','--log-every','1']
t=time.monotonic()
for n in (1,2):
 with (P/f'CPU-STEP{n}.log').open('wb')as f:res=subprocess.run(cmd+['--stop-after-steps',str(n)],stdout=f,stderr=subprocess.STDOUT)
 assert res.returncode==0,(n,res.returncode)
 ck=torch.load(run/'checkpoint.pt',map_location='cpu',weights_only=True);assert ck['step']==n and 'optimizer'in ck
 print('synthetic CLI step',n,sha(run/'checkpoint.pt'),flush=True)
engine=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink'
report=P/'SYNTHETIC-EXPORT.json';network=P/'SYNTHETIC-NOT-CANDIDATE.bnn'
with (P/'EXPORT.log').open('wb')as f:res=subprocess.run([sys.executable,str(tools/'nnue_export.py'),'--run',str(run),'--pack',str(pack),'--out',str(network),'--report',str(report),'--engine',str(engine),'--check-fens',str(P/'synthetic-check-fens.txt'),'--checkpoint','checkpoint.pt'],stdout=f,stderr=subprocess.STDOUT)
assert res.returncode==0,res.returncode
v=json.load(report.open());assert v['q3_gates']['Q3_FID_max_abs_cp_le_1.1']and v['engine_cross_check']=={'positions':16,'mismatches':0}
summary=dict(synthetic_only=True,no_project_data=True,no_project_weights=True,train_rows=128,validation_rows=64,actual_cpu_optimizer_steps=2,checkpoint_resume_verified=True,train_script_sha256=sha(tools/'nnue_train.py'),export_script_sha256=sha(tools/'nnue_export.py'),engine_sha256=sha(engine),checkpoint_sha256=sha(run/'checkpoint.pt'),synthetic_export_sha256=sha(network),export_fidelity_max_cp=v['fidelity_export_grid']['max_abs_cp'],engine_cross_check=v['engine_cross_check'],wall_s=time.monotonic()-t,production_training_started=False,training_authorized=False)
(P/'CLI-SMOKE-RECEIPT.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
