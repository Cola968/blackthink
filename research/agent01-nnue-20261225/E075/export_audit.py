from pathlib import Path
import sys,json,csv,hashlib,subprocess,shutil,gzip,os
import numpy as np,torch
ROOT=Path.cwd();T=ROOT/'gen17-pipeline-audit-20261225/tools';sys.path.insert(0,str(T))
import nnue_train as nt,nnue_export as ex
torch.set_num_threads(1);torch.set_num_interop_threads(1)
P=ROOT/'day25-expansion/fresh80k';pk=P/'RESEARCH-ONLY-E070-pack-80000';R=Path(__file__).resolve().parent
def sha(p):
 with open(p,'rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,z):p.write_text(json.dumps(z,indent=2)+'\n')
assert sha(pk/'manifest.json')=='e5f14c54fea5d9b60267939b05a348a581395e359eb32fc57ffdbe98781e9852'
engine=ROOT/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink'
assert sha(engine)=='d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b'
fens=P/'NEW-DEVVAL-Q3-FENS.txt'
data=nt.load_split(pk,'validation');d=nt.decode(torch.from_numpy(data),2,1,need_classical=False);bucket=d['bucket'].numpy();games=data[:,28:32].copy().view('<u4').reshape(-1);rows=[q for q in map(json.loads,(P/'MATCHED-FRESH80K-ROWS.jsonl').open())if q['split']=='validation']
assert len(rows)==len(data)==496 and all(int(q['index'])==int(games[i])for i,q in enumerate(rows))
ref={}
for i in range(6):
 p=ROOT/f'day25-expansion/fresh-pilot/dev-reference/worker{i}';rec=json.load((p/'RECEIPT.json').open());f=p/'RAW.tsv';assert sha(f)==rec['raw_sha256']
 for z in csv.DictReader(f.open(),delimiter='\t'):
  k=int(z['position']);assert k not in ref
  if int(z['actual_nodes'])==200000 and int(z['depth'])>=2 and abs(int(z['score']))<31872:ref[k]=int(z['score'])
ix=np.array([i for i,q in enumerate(rows)if q['id']in ref]);y=np.array([ref[rows[i]['id']]for i in ix]);assert len(ix)==493;bb=bucket[ix];gg=games[ix];mask=(bb[:,None]==bb[None,:])&(gg[:,None]!=gg[None,:]);cnt=mask.sum(1);ok=cnt>0
sg=lambda a:1/(1+np.exp(-np.clip(a/400.,-700,700)))
target=sg(y[:,None]-y[None,:])
def pred(q):
 out=[]
 for j in range(0,len(data),128):out+=ex.quantised_cp_batch(q,{k:v[j:j+128]for k,v in d.items()}).numpy().tolist()
 return np.array(out)
def stats(a):
 a=a[ix];err=((sg(a[:,None]-a[None,:])-target)**2*mask).sum(1)/np.maximum(cnt,1)
 return dict(anchor_balanced_mse=float(err[ok].mean()),pair_sign_agree=float((((np.sign(a[:,None]-a[None,:])==np.sign(y[:,None]-y[None,:]))&mask).sum())/mask.sum()),raw_200k_mae=float(np.abs(a-y).mean()))
base=ROOT/'gen17-recovery/gen13-c0.bnn';assert sha(base)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
q0=ex.read_btnn(base);p0=pred(q0);base_stat=stats(p0);result=[];preds={};portable=R/'PORTABLE-DELTAS';portable.mkdir(exist_ok=True);recipes=[]
for seed in (79,83):
 for arm in ('rank0','rank025'):
  p=R/f'seed{seed}-{arm}';out=p/'trainer';bn=p/f'RESEARCH-ONLY-E075-seed{seed}-{arm}.bnn';er=p/'EXPORT.json'
  assert shutil.disk_usage(R).free>=1536*1024**2
  with (p/'EXPORT.log').open('wb')as f:res=subprocess.run([sys.executable,str(T/'nnue_export.py'),'--run',str(out),'--pack',str(pk),'--out',str(bn),'--report',str(er),'--engine',str(engine),'--check-fens',str(fens)],stdout=f,stderr=subprocess.STDOUT)
  assert res.returncode==0
  z=json.load(er.open());assert z['trained_steps']==368 and z['q3_gates']['Q3_FID_max_abs_cp_le_1.1']and z['engine_cross_check']=={'positions':16,'mismatches':0}
  q=ex.read_btnn(bn);a=pred(q);preds[seed,arm]=a
  changes={k:int(np.count_nonzero(getattr(q,k)!=getattr(q0,k)))for k in ('w0','b0','w1','b1')}
  delta=a-p0;rec=dict(seed=seed,arm=arm,steps=z['trained_steps'],bnn=str(bn.relative_to(R)),bnn_sha256=sha(bn),q3_max_cp=z['fidelity_export_grid']['max_abs_cp'],engine_parity=z['engine_cross_check'],integer_weight_changes=changes,dev_eval_changed_vs_Gen13=int(np.count_nonzero(delta)),dev_eval_mae_vs_Gen13=float(np.abs(delta).mean()),**stats(a))
  rec['checkpoints']={str(x.relative_to(R)):sha(x) for x in out.glob('*.pt')}
  r=json.load((out/'RANK-COVERAGE.json').open()) if (out/'RANK-COVERAGE.json').exists() else None
  rec['rank_coverage']=r
  save(p/'MATCHED-RESULT.json',rec);result.append(rec);print('actual export',rec,flush=True)
  raw=bn.read_bytes();b0=base.read_bytes();assert len(raw)==len(b0)
  xor=lambda a,b:np.bitwise_xor(np.frombuffer(a,'u1'),np.frombuffer(b,'u1')).tobytes()
  z=gzip.compress(xor(raw,b0),compresslevel=9,mtime=0);f=portable/f'seed{seed}-{arm}.xor.gz';f.write_bytes(z)
  recovered=xor(gzip.decompress(f.read_bytes()),base.read_bytes());assert hashlib.sha256(recovered).hexdigest()==rec['bnn_sha256']
  recipes.append(dict(seed=seed,arm=arm,bnn_sha256=rec['bnn_sha256'],delta=f.name,delta_sha256=sha(f),delta_bytes=f.stat().st_size,restore_sha_verified=True))
checks=[]
for seed in (79,83):
 r0=next(x for x in result if x['seed']==seed and x['arm']=='rank0');r=next(x for x in result if x['seed']==seed and x['arm']=='rank025')
 delta=preds[seed,'rank025']-preds[seed,'rank0']
 c=dict(seed=seed,actual_dev_changed=int(np.count_nonzero(delta)),actual_dev_mae=float(np.abs(delta).mean()),rank_sign_vs_control_pp=100*(r['pair_sign_agree']-r0['pair_sign_agree']),rank_sign_vs_Gen13_pp=100*(r['pair_sign_agree']-base_stat['pair_sign_agree']),pair_mse_delta=r['anchor_balanced_mse']-r0['anchor_balanced_mse'],raw_mae_vs_Gen13_cp=r['raw_200k_mae']-base_stat['raw_200k_mae'])
 c['gate_pass']=bool(c['actual_dev_changed']>=50 and c['actual_dev_mae']>=1 and c['rank_sign_vs_control_pp']>=.25 and c['rank_sign_vs_Gen13_pp']>=.25 and c['pair_mse_delta']<=0 and c['raw_mae_vs_Gen13_cp']<=2);checks.append(c)
save(portable/'MANIFEST.json',dict(scope='Research only portable E075 exact from original Gen13 BNN',original_sha256=sha(base),recipes=recipes))
save(R/'RESULT.json',dict(scope='E075 fresh-only actual training and export; correlated dev proxies not independent Elo; no matches',rows=493,unordered_pairs=int(mask.sum()//2),Original_Gen13=base_stat,results=result,checks=checks,match_gate=all(c['gate_pass'] for c in checks),production_approved=False,champion_approved=False,global_historical_clearance=False,remaining_bytes=shutil.disk_usage(R).free))
print('GATE',checks,flush=True)
