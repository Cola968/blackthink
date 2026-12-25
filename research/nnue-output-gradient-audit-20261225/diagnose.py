"""Read-only output-coordinate derivative diagnostic; never modifies or trains a net.
Existing own exact technical devval + prior teacher scores; two game/symmetry-disjoint cohorts."""
from pathlib import Path
import numpy as np,json,csv,hashlib
P=Path('.').resolve();B=P.parents[1];A=P.parent/'nnue-channel-audit'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
report=dict(scope='descriptive analytic derivative at unchanged Gen13 output grid, no optimization/update/label generation, repeated unsealed technical devval cohorts; same own search teacher reference not objective Elo',training_authorized=False,component='SCReLU output grid-coordinate d(sigmoid squared MSE)/d(weight), continuous surrogate before integer truncation, no AdamW moments or step estimates',net_sha256='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96',cohorts={},comparisons={})
base=B/'gen17-recovery/gen13-c0.bnn';assert sha(base)==report['net_sha256']
def sig(x):return 1/(1+np.exp(-np.clip(x,-20000,20000)/400))
allg={};allse={};counts={};game=[];sym=[]
for name,folder in [('old','gen17-teacher-strategy-20261225'),('new','gen17-teacher-strategy-confirm-20261225')]:
 S=B/folder;rows=[json.loads(l)for l in (S/'FROZEN-COHORT.jsonl').open()];n=len(rows)
 game.append({r['game_id']for r in rows});sym.append({r['network_symmetry_sha256']for r in rows})
 assert len(game[-1])==len(sym[-1])==n and all(r['split']=='devval' for r in rows)
 meta=list(csv.DictReader((A/f'{name}-meta.tsv').open(),delimiter='\t'));assert len(meta)==n
 acc=np.fromfile(A/f'{name}-acc.i16',dtype='<i2').reshape(n,1024).astype(np.float64);bucket=np.array([int(r['bucket'])for r in meta]);cp=np.array([int(r['score'])for r in meta])
 y40=np.array([r['teacher_cp_stm']for r in rows]);nodes40=np.array([r['actual_nodes']for r in rows])
 if name=='new':
  z=[json.loads(l)for l in (S/'RAW-G13-40K.jsonl').open()];assert all(t['idx']==i for i,t in enumerate(z));y40=np.array([t['cp']for t in z]);nodes40=np.array([t['nodes']for t in z])
 z=[json.loads(l)for l in (S/'RAW-G13-800K.jsonl').open()];assert len(z)==n and all(t['idx']==i for i,t in enumerate(z))
 y8=np.array([t['cp']for t in z]);nodes8=np.array([t['nodes']for t in z]);valid=(np.abs(y40)<29000)&(np.abs(y8)<29000)&(nodes40==40000)&(nodes8==800000)
 target={'raw40k':y40,'affine40k':(y40-28.5)/1.134,'deep800k':y8}
 pred=sig(cp);c2=np.clip(acc,0,255)**2/(255**2*64)
 gg={};ss={};counts[name]={};report['cohorts'][name]=dict(n=n,common=int(valid.sum()),cohort_sha=sha(S/'FROZEN-COHORT.jsonl'),activation_sha=sha(A/f'{name}-acc.i16'),buckets={})
 for k in range(8):
  m=valid&(bucket==k);counts[name][k]=int(m.sum());gg[k]={};ss[k]={};report['cohorts'][name]['buckets'][str(k)]={'n':int(m.sum()),'targets':{}}
  assert m.sum()>=2
  for t,y in target.items():
   factor=2*(pred[m]-sig(y[m]))*pred[m]*(1-pred[m]);g=factor[:,None]*c2[m];avg=g.mean(axis=0);se=g.std(axis=0,ddof=1)/np.sqrt(m.sum());gg[k][t]=avg;ss[k][t]=se
   bias=factor/(255**2*64)
   report['cohorts'][name]['buckets'][str(k)]['targets'][t]=dict(mean_abs_coordinate_gradient=float(np.mean(abs(avg))),max_abs_coordinate_gradient=float(np.max(abs(avg))),zero_coordinate_count=int((avg==0).sum()),bias_grid_mean_gradient=float(bias.mean()),mean_abs_single_position_coordinate=float(np.mean(abs(g))),mean_to_single_abs_ratio=float(np.mean(abs(avg))/np.mean(abs(g))))
 allg[name]=gg;allse[name]=ss
assert not game[0]&game[1] and not sym[0]&sym[1]
def compare(a,b,sa=None,sb=None):
 active=(a!=0)&(b!=0)
 # Frozen top 10% of old/source abs gradient strength; deterministic ties by index.
 ix=np.argsort(-abs(a),kind='stable')[:103];m=active[ix];agree=np.sign(a[ix])==np.sign(b[ix])
 result=dict(cosine=float(np.dot(a,b)/(np.linalg.norm(a)*np.linalg.norm(b))),sign_agreement_nonzero=float((np.sign(a[active])==np.sign(b[active])).mean()),top103_nonzero=int(m.sum()),top103_sign_agreement=float(agree[m].mean()),top103_target_abs_mean=float(abs(b[ix]).mean()))
 if sa is not None and sb is not None:
  stable=(np.abs(a[ix])>1.96*sa[ix])&(np.abs(b[ix])>1.96*sb[ix])&m
  result['top103_both_nominal_gt1p96_se']=int(stable.sum())
  result['top103_both_nominal_agree']=int((agree&stable).sum())
 return result
for k in range(8):
 a,b=allg['old'][k],allg['new'][k];sa,sb=allse['old'][k],allse['new'][k]
 report['comparisons'][str(k)]=dict(
  old_n=counts['old'][k],new_n=counts['new'][k],
  across_cohort={t:compare(a[t],b[t],sa[t],sb[t])for t in a},
  target_same_cohort={n:{t:compare(g['deep800k'],g[t])for t in ('raw40k','affine40k')}for n,g in [('old',a),('new',b)]},
  cross_target={t:compare(a[t],b['deep800k'],sa[t],sb['deep800k']) for t in ('raw40k','affine40k')})
# Save raw coordinate means for reproducibility, not updated weights or model.
raw={n:{str(k):{t:{'mean':v.tolist(),'se':allse[n][k][t].tolist()} for t,v in ts.items()}for k,ts in g.items()}for n,g in allg.items()}
(P/'RAW-GRADIENTS.json').write_text(json.dumps(raw,separators=(',',':'))+'\n');(P/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
for k,r in report['comparisons'].items():print(k,r['old_n'],r['new_n'],'deep across',r['across_cohort']['deep800k']['cosine'],r['across_cohort']['deep800k']['top103_sign_agreement'],'raw/affine->deep other',r['cross_target']['raw40k']['cosine'],r['cross_target']['affine40k']['cosine'])
