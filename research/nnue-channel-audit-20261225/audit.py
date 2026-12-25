"""Diagnostic-only channel-level audit. No training, no labels, no network changes.
Reuses existing two discrete unsealed technical devval cohorts; no claim of fresh training holdout."""
from pathlib import Path
import numpy as np, json, csv, hashlib, subprocess
P=Path(__file__).resolve().parent;B=P.parents[1]
def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
net=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn'
assert sha(net)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
x=net.read_bytes();assert x[:4]==b'BTNN'
header=np.frombuffer(x[:48],dtype='<u4',offset=4);assert tuple(header[:8])==(2,2,2,6144,512,8,1,255)
off=128+6144*512*2+512*2
w=np.frombuffer(x,dtype='<i2',count=8*2*512,offset=off).reshape(8,2,512).astype(np.int64)
bias=np.frombuffer(x,dtype='<i4',count=8,offset=off+8*2*512*2).astype(np.int64)
report=dict(diagnostic_only=True,training_authorized=False,net_sha256=sha(net),scope='two existing technical devval cohorts, NOT representative or untouched holdout; no labels or optimization',cohorts={},cross_cohort={},output_weights={})
all_lanes=[];all_active=[];all_phases=[];all_buckets=[];ids=[];sym=[]
for name,folder in [('old','gen17-teacher-strategy-20261225'),('new','gen17-teacher-strategy-confirm-20261225')]:
 src=B/folder/'FROZEN-COHORT.jsonl';rows=[json.loads(l)for l in src.open()]
 assert all(r['split']=='devval' and r['pilot_id']==i for i,r in enumerate(rows))
 ids.append({r['game_id'] for r in rows});sym.append({r['network_symmetry_sha256'] for r in rows});assert len(ids[-1])==len(sym[-1])==len(rows)
 fs=P/f'{name}-fixtures.tsv';fs.write_text(''.join(r['fen']+'\n' for r in rows));ts=P/f'{name}-meta.tsv';raw=P/f'{name}-acc.i16';subprocess.run([str(P/'activation'),str(fs),str(net),str(ts),str(raw)],check=True)
 meta=list(csv.DictReader(ts.open(),delimiter='\t'));assert len(meta)==len(rows)
 a=np.fromfile(raw,dtype='<i2').reshape(len(rows),2,512).astype(np.int64);bucket=np.array([int(r['bucket']) for r in meta]);score=np.array([int(r['score']) for r in meta])
 phase=np.array([r['phase'] for r in rows]);c=np.clip(a,0,255);contrib=c*c*w[bucket];s=contrib.sum(axis=(1,2))+bias[bucket]
 exact=np.clip(np.sign(s)*(np.abs(s)*400//(255*255*64)),-20000,20000)
 assert np.array_equal(exact,score)
 prior=list(csv.DictReader((B/'day25-expansion/nnue'/f'{name}-static.tsv').open(),delimiter='\t'))
 assert all(int(r['gen13'])==v and int(r['bucket'])==b for r,v,b in zip(prior,score,bucket)) and len(prior)==len(rows)
 def group(m):
  av=a[m];cv=contrib[m];pos=(av>0);abscon=np.abs(cv);tot=abscon.sum(axis=(1,2))
  top=np.sort(abscon.reshape(len(av),-1),axis=1)[:,-16:].sum(axis=1)
  unit=av.reshape(-1,512);rf=pos.reshape(-1,512).mean(axis=0)
  return dict(n=int(m.sum()),nonpositive=float((av<=0).mean()),interior=float(((av>0)&(av<255)).mean()),upper_clip=float((av>=255).mean()),strict_over=float((av>255).mean()),near_zero_fraction=float((np.abs(av)<=2).mean()),min=int(av.min()),max=int(av.max()),units_never_positive=int((rf==0).sum()),units_active_lt1pct=int((rf<.01).sum()),unit_active_quantiles=np.quantile(rf,[0,.1,.25,.5,.75,.9,1]).tolist(),median_top16_abs_contribution_share=float(np.median(np.divide(top,tot,out=np.zeros_like(top,dtype=float),where=tot!=0))),positive_zero_output_weight_fraction=float(((w[bucket[m]]==0)&pos).sum()/max(1,pos.sum())),score_mae_reconstruction=0)
 groups={'all':group(np.ones(len(rows),bool))}
 for k in sorted(set(phase)):groups['phase_'+k]=group(phase==k)
 for k in sorted(set(bucket)):groups['bucket_'+str(k)]=group(bucket==k)
 active=(a>0).sum(axis=(0,1));raw_clipped=(a>=255).sum(axis=(0,1));all_lanes.append(a);all_active.append(active);all_phases.append(phase);all_buckets.append(bucket)
 report['cohorts'][name]=dict(source_sha256=sha(src),fixture_sha256=sha(fs),metadata_sha256=sha(ts),acc_sha256=sha(raw),n=len(rows),groups=groups,unit_positive_count=active.tolist(),unit_upperclip_count=raw_clipped.tolist(),perspective_positive_rates=(a>0).mean(axis=0).tolist())
assert not ids[0]&ids[1] and not sym[0]&sym[1]
a,b=all_active
report['cross_cohort']=dict(game_overlap=0,symmetry_overlap=0,units_never_positive_old=int((a==0).sum()),units_never_positive_new=int((b==0).sum()),units_never_positive_both=int(((a==0)&(b==0)).sum()),units_active_lt1pct_both=int(((a/(len(all_lanes[0])*2)<.01)&(b/(len(all_lanes[1])*2)<.01)).sum()),unit_active_rate_pearson=float(np.corrcoef(a,b)[0,1]))
for k in range(8):
 report['output_weights'][str(k)]=dict(zero=int((w[k]==0).sum()),abs_ge_127=int((np.abs(w[k])>=127).sum()),min=int(w[k].min()),max=int(w[k].max()),single_weight_max_cp_step=400/64)
(P/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(cross=report['cross_cohort'],all={k:v['groups']['all'] for k,v in report['cohorts'].items()}),indent=2))
