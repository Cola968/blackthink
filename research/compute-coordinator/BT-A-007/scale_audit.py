"""Read-only descriptive score-scale stats; no weight/label changes, training, game tests or new teacher search."""
import pathlib,json,csv,hashlib,collections,numpy as np,struct
P=pathlib.Path(__file__).resolve().parent;B=P.parents[1];S=B/'gen17-teacher-strategy-confirm-20261225';sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest(); prep=json.loads((P/'PREPARE.json').read_text());assert prep['n']==704 and prep['all_legal_replay'];co=[json.loads(s) for s in (S/'FROZEN-COHORT.jsonl').read_text().splitlines()];assert all(sha(S/f)==v for f,v in prep['source_sha256'].items());a=list(csv.DictReader((P/'static.local.tsv').open(),delimiter='\t'));assert len(a)==704 and all(int(r['id'])==i for i,r in enumerate(a));N=704;phase=np.array([r['phase'] for r in co]);strata=np.array([r['stratum'] for r in co]);stm=np.array([r['stm'] for r in co]);bucket=np.array([int(r['bucket']) for r in a]);x=np.array([int(r['gen13']) for r in a],float);values={k:np.array([int(r[k]) for r in a],float) for k in ('b500_s1','b500_s2')};
for n in (40,80,160,400,800):values[f'gen13_{n}k']=np.array([int(json.loads(l)['cp']) for l in (S/f'RAW-G13-{n}K.jsonl').open()],float)
valid=np.logical_and.reduce([np.abs(v)<29000 for v in values.values()]);exact=np.ones(N,bool);exact[[r['idx'] for r in prep['short_budget_rows']]]=False
pop=json.loads((S/'FROZEN-POPULATION.json').read_text())['population_game_weight'];w=np.array([pop[s]/sum(strata==s) for s in strata]);assert abs(w.sum()-1)<1e-10
keys=[r['network_symmetry_sha256'] for r in co];k64=np.array([int.from_bytes(bytes.fromhex(t)[:8],'little') for t in keys],dtype='<u8');D=B/'gen17-night/day25-crosscloud';pins={D/'claude-1114/available-claude-union-v4.u64':'89c3218445ff398a526dcb8aa38709cfde90a5edb4225bc40ac8f3cc36e3f48f',B/'compute-coordinator-20261225/BT-B-002/played-paths.u64':'b4d719032e51eb5ae74b09367a316c683753bc53e8205475a7b77a1123f1e902',B/'kaggle-partial-holdout/tierA-positions.u64':'aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd',B/'kaggle-partial-holdout/tierB-positions.u64':'0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8'};hits=np.zeros(N,bool);source_hits={}
for p,h in pins.items():
 assert sha(p)==h;u=np.fromfile(p,'<u8');assert np.all(u[1:]>u[:-1]);i=np.searchsorted(u,k64);ok=(i<len(u))&(u[np.minimum(i,len(u)-1)]==k64);hits|=ok;source_hits[str(p.relative_to(B))]=int(ok.sum())
p=D.parent/'static-tech-fresh-20261225/full-path-keys.txt';assert sha(p)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50';st=set(p.read_text().splitlines());ok=np.array([k in st for k in keys]);hits|=ok;source_hits[str(p.relative_to(B))]=int(ok.sum())

def avg(a,ww):return float(np.sum(a*ww)/np.sum(ww))
def fit(x,y,ww):
 ww=ww/ww.sum();mx=np.sum(ww*x);my=np.sum(ww*y);v=np.sum(ww*(x-mx)**2);xx=np.sum(ww*x*x);
 return (float(np.sum(ww*x*y)/xx),float(np.sum(ww*(x-mx)*(y-my))/v),float(my-np.sum(ww*(x-mx)*(y-my))/v*mx))
def stats(x,y,mask,bootstrap=False):
 xx=x[mask];yy=y[mask];ww=w[mask];g=strata[mask];n=len(xx)
 if n<12:return {'n':n,'insufficient':True}
 slope,affine,intercept=fit(xx,yy,ww);diff=yy-xx;out={'n':n,'sample_weight':float(ww.sum()),'origin_slope':slope,'affine_slope':affine,'intercept_cp':intercept,'raw_mae_to_gen13_static_cp':avg(np.abs(diff),ww),'mean_signed_delta_cp':avg(diff,ww),'raw_rmse_cp':float(np.sqrt(avg(diff**2,ww))),'origin_residual_mae_cp':avg(np.abs(yy-slope*xx),ww),'affine_residual_mae_cp':avg(np.abs(yy-affine*xx-intercept),ww),'correlation_unweighted':float(np.corrcoef(xx,yy)[0,1]),'sign_disagreement_nozero':int(((xx*yy)<0).sum())}
 if bootstrap:
  rng=np.random.default_rng(202612251146); groups=[np.where(g==s)[0] for s in np.unique(g)];indices=np.concatenate([rng.choice(v,size=(4000,len(v)),replace=True) for v in groups],axis=1);X=xx[indices];Y=yy[indices];W=ww[indices];W=W/W.sum(axis=1,keepdims=True);mx=(W*X).sum(1);my=(W*Y).sum(1);b=(W*X*Y).sum(1)/(W*X*X).sum(1);bx=(W*(X-mx[:,None])*(Y-my[:,None])).sum(1)/(W*(X-mx[:,None])**2).sum(1);bi=my-bx*mx;out['origin_slope_ci95']=np.quantile(b,[.025,.975]).tolist();out['affine_slope_ci95']=np.quantile(bx,[.025,.975]).tolist();out['intercept_cp_ci95']=np.quantile(bi,[.025,.975]).tolist()
 return out
# Fixed hash split by unique game ID, no target-aware fitting/selection.
fold=np.array([int(hashlib.sha256(('BT-A-007:'+r['game_id']).encode()).hexdigest(),16)%2 for r in co]);
def cv(y,mask):
 pred={k:np.full(N,np.nan) for k in ('baseline_scale1','global_origin_scale','bucket_origin_scale','global_affine','bucket_affine','fixed_1_134')};fits=[]
 for f in (0,1):
  tr=mask&(fold!=f);te=mask&(fold==f);s,b,c=fit(x[tr],y[tr],w[tr]);pred['baseline_scale1'][te]=x[te];pred['fixed_1_134'][te]=1.134*x[te];pred['global_origin_scale'][te]=s*x[te];pred['global_affine'][te]=b*x[te]+c;bs={}
  for k in range(8):
   t=tr&(bucket==k);tt=te&(bucket==k);ss,bb,cc=fit(x[t],y[t],w[t]) if sum(t)>=12 else (s,b,c);pred['bucket_origin_scale'][tt]=ss*x[tt];pred['bucket_affine'][tt]=bb*x[tt]+cc;bs[str(k)]={'train_n':int(sum(t)),'origin_slope':ss,'affine_slope':bb,'intercept':cc}
  fits.append({'fold':f,'train_n':int(sum(tr)),'test_n':int(sum(te)),'global_origin_slope':s,'bucket_fit':bs})
 return {'heldout_prediction_mae_to_y_cp':{k:avg(np.abs(p[mask]-y[mask]),w[mask]) for k,p in pred.items()},'fit_receipts':fits}
report={'scope':'preexisting 704 own game-disjoint technical devval positions, rare-aware game population weights; raw common nonmate only, no candidate edits/training/playing. Unknown B500 own historical training membership, not gold holdout. 40k source CP constrained by original filter; baseline static vs same-engine deeper search not objective truth. CV is descriptive scalar regression on disjoint games, not NNUE training or recommendation for promotion.','source_hashes':prep['source_sha256'],'static_tsv_sha256':sha(P/'static.local.tsv'),'static_driver_sha256':sha(P/'static'),'fixture_sha256':prep['fixtures_sha256'],'n':N,'common_nonmate':int(valid.sum()),'exact_budget_nonmate':int((valid&exact).sum()),'known_path_exclusions':{'source_hits':source_hits,'total_unique_hit':int(hits.sum()),'valid_clean':int((~hits&valid).sum()),'unknown_other_historical_and_training_paths':True},'population_weights':pop,'raw_nonmate':{},'clean_exact_sensitivity':{},'clipped_sensitivity':{},'by_material_bucket':{},'by_phase':{},'crossvalidated':{},'training_authorized':False}
for name,y in values.items():
 report['raw_nonmate'][name]=stats(x,y,valid,True);report['clean_exact_sensitivity'][name]=stats(x,y,valid&exact&~hits,True);report['clipped_sensitivity'][name]=stats(np.clip(x,-1000,1000),np.clip(y,-1000,1000),valid,False);report['by_material_bucket'][name]={str(k):stats(x,y,valid&(bucket==k),True) for k in range(8)};report['by_phase'][name]={s:stats(x,y,valid&(phase==s),True) for s in np.unique(phase)};report['crossvalidated'][name]=cv(y,valid)
# Actual exported integer parameters, not inferred from slope.
files={'gen13':(B/'gen17-recovery/gen13-c0.bnn','134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'),'b500_s1':(P/'b500-s1.bnn','1e1477c1933f478c34d29931efa6a2f339cfbd6265fbe34f8d91bd0cba912e03'),'b500_s2':(P/'b500-s2.bnn','5449b19cbcdd5f7e9a3f0412c61a8901ce47bf17bcecfbd76f6fed7caec3acf5')}
def parse(p,h):
 assert sha(p)==h;d=p.read_bytes();assert struct.unpack_from('<11IQ',d,4)==(2,2,2,6144,512,8,1,255,64,400,1,6308896);assert hashlib.sha256(d[:56]+d[88:120]+d[128:]).digest()==d[56:88];i=128;r={}
 for k,n,t in [('l0w',6144*512,'<i2'),('l0b',512,'<i2'),('l1w',8192,'<i2'),('l1b',8,'<i4')]:v=np.frombuffer(d,dtype=t,count=n,offset=i);i+=v.nbytes;r[k]=v.astype(np.int64)
 assert i==len(d);return r
nets={k:parse(p,h) for k,(p,h) in files.items()};report['network_hashes']={k:h for k,(p,h) in files.items()};report['integer_deltas']={}
for k in ('b500_s1','b500_s2'):
 report['integer_deltas'][k]={}
 for layer,a in nets['gen13'].items():
  dd=nets[k][layer]-a;ad=np.abs(dd);report['integer_deltas'][k][layer]={'n':len(a),'changed':int((ad>0).sum()),'changed_pct':100*float((ad>0).mean()),'mean_abs_qstep':float(ad.mean()),'max_abs_qstep':int(ad.max())}
(P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True));print(json.dumps({'n':N,'valid':report['common_nonmate'],'hits':report['known_path_exclusions'],'slope':{k:(v['origin_slope'],v['origin_slope_ci95'],v['affine_slope'],v['intercept_cp'],v['raw_mae_to_gen13_static_cp']) for k,v in report['raw_nonmate'].items()},'buckets':{k:{j:round(v['origin_slope'],4) for j,v in vv.items()} for k,vv in report['by_material_bucket'].items()},'cv':{k:v['heldout_prediction_mae_to_y_cp'] for k,v in report['crossvalidated'].items()},'integer_deltas':report['integer_deltas']},indent=2))
