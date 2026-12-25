"""Actual compatible private source commit bd205108..., entirely synthetic local CPU train/export/widen smoke."""
from pathlib import Path
import hashlib,json,subprocess,sys,torch,struct,concurrent.futures,os,time
P=Path(__file__).resolve().parent;B=P.parents[1];TOOLS=P/'tools'
sys.path.insert(0,str(TOOLS));import nnue_train as nt,nnue_export as ex,chess
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
m=json.load((P/'SOURCE-MANIFEST.json').open());assert m['commit']=='bd20510898f79f3e14fa7063b28bc2f1e5420fd4'
for p,v in m['files'].items():
 if not v.get('error'):assert sha(P/p)==v['sha256']
pack=B/'day25-expansion/true20k-pilot-preflight/cli-smoke/synthetic-pack';pman=json.load((pack/'manifest.json').open());assert pman['synthetic_only']and pman['not_project_data']
fens=B/'day25-expansion/true20k-pilot-preflight/cli-smoke/synthetic-check-fens.txt';assert len(fens.read_text().splitlines())==16
engine=P/'blackthink-wide-v3';assert engine.exists()
def train(width,steps,epochs,init=None):
 out=P/f'SYNTHETIC-H{width}-RUN';out.mkdir()
 cmd=[sys.executable,str(TOOLS/'nnue_train.py'),'--pack',str(pack),'--out',str(out),'--arch','3','--bucket-scheme','1','--hidden',str(width),'--epochs',str(epochs),'--batch','64','--lr','0.001','--lr-final-ratio','.1','--wdl-lambda','0','--seed','79','--device','cpu','--threads','4','--qat','--save-best','--checkpoint-every','2','--log-every','2']
 if init:cmd+=['--init-checkpoint',str(init),'--widen-init']
 start=time.monotonic()
 for step in (steps//4,steps):
  if step<1:step=1
  with (P/f'H{width}-step{step}.log').open('wb')as f:res=subprocess.run(cmd+['--stop-after-steps',str(step)],stdout=f,stderr=subprocess.STDOUT)
  assert res.returncode==0,(width,step,res.returncode)
  ck=torch.load(out/'checkpoint.pt',map_location='cpu',weights_only=True);assert ck['step']==step and 'optimizer'in ck
  print('actual synthetic step',width,step,flush=True)
 bn=P/f'SYNTHETIC-NOT-CANDIDATE-H{width}.bnn';er=P/f'H{width}-EXPORT.json'
 with (P/f'H{width}-EXPORT.log').open('wb')as f:res=subprocess.run([sys.executable,str(TOOLS/'nnue_export.py'),'--run',str(out),'--pack',str(pack),'--out',str(bn),'--report',str(er),'--engine',str(engine),'--check-fens',str(fens)],stdout=f,stderr=subprocess.STDOUT)
 assert res.returncode==0,(width,res.returncode)
 e=json.load(er.open());header=struct.unpack_from('<4sIIIIIIIiiiIQ',bn.read_bytes(),0);expected=(3,3,3)if width>512 else(2,2,3)
 assert header[1:4]==expected and header[5]==width and e['q3_gates']['Q3_FID_max_abs_cp_le_1.1']and e['engine_cross_check']=={'positions':16,'mismatches':0}
 return dict(width=width,actual_steps=steps,actual_synthetic_exposures=steps*64,checkpoint_sha256=sha(out/'checkpoint.pt'),bnn_sha256=sha(bn),header_version=header[1],arch_id=header[2],feature_set=header[3],q3_max_cp=e['fidelity_export_grid']['max_abs_cp'],engine_parity=e['engine_cross_check'],wall_s=time.monotonic()-start)
base=train(512,4,2);basept=P/'SYNTHETIC-H512-RUN/checkpoint.pt';baseq=ex.read_btnn(P/'SYNTHETIC-NOT-CANDIDATE-H512.bnn');state=torch.load(basept,map_location='cpu',weights_only=True)['model'];neutral={}
for H in (768,1024):
 widened=nt.widen_a3_state(state,H);q=ex.quantise(widened,scheme=1,arch=3) if 'arch' in __import__('inspect').signature(ex.quantise).parameters else ex.quantise(widened,scheme=1)
 # Ensure A3 (architecture metadata provided by quantise signature).
 if hasattr(q,'arch'):assert q.arch==3
 q.provenance=bytes(32);f=P/f'SYNTHETIC-NEUTRAL-H{H}.bnn';ex.write_btnn(q,f);read=ex.read_btnn(f);header=struct.unpack_from('<4sIIIIIIIiiiIQ',f.read_bytes(),0);assert header[1:4]==(3,3,3)and header[5]==H
 fen=fens.read_text().splitlines();diff=[ex.ref_cp_fen(read,x)-ex.ref_cp_fen(baseq,x)for x in fen];assert all(x==0 for x in diff)
 eng=[ex.engine_eval(engine,f,x)-ex.ref_cp_fen(read,x)for x in fen];assert all(x==0 for x in eng)
 neutral[str(H)]=dict(synthetic_neutral_sha256=sha(f),exact_integer_start_parity=16,engine_parity=16,added_output_weights_zero=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=2)as x:wide=list(x.map(lambda h:train(h,32,16,basept),(768,1024)))
r=dict(scope='Actual exact private current code branch synthetic-only local CPU v3 A3 compatibility, no project data or model weights, no strength claim',source_commit=m['commit'],source_manifest_sha256=sha(P/'SOURCE-MANIFEST.json'),actual_engine_sha256=sha(engine),synthetic_pack_sha256=sha(pack/'manifest.json'),base=base,neutral=neutral,wide=wide,production_candidate=False,champion_approved=False)
(P/'REPORT.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
