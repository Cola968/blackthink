"""Static full factorial attribution only. No hybrid export/search or training."""
import pathlib,json,csv,hashlib,math,numpy as np
P=pathlib.Path(__file__).resolve().parent;B=P.parents[1];A=P.parent/'BT-A-007';S=B/'gen17-teacher-strategy-confirm-20261225';sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest();assert sha(S/'FROZEN-COHORT.jsonl')=='ba570f8df0eeae08ef5c54148a2e60aad73707c997f6778931fc98b14c2b07c5';assert sha(A/'static.local.tsv')=='bbc85dc6ffb41584597236915889629d716ab2d2ee89fbdf03398a765b3b9266';assert 'BT-A-008 EXIT=0' in (P/'run.log').read_text();co=[json.loads(l) for l in (S/'FROZEN-COHORT.jsonl').open()];N=len(co);assert N==704;strata=np.array([r['stratum'] for r in co]);stm=np.array([r['stm'] for r in co]);pop=json.loads((S/'FROZEN-POPULATION.json').read_text())['population_game_weight'];w=np.array([pop[s]/sum(strata==s) for s in strata]);prior=json.loads((A/'REPORT.json').read_text());assert sha(A/'REPORT.json')=='f3f5971c9448f7122791c1ec1dd18e4c7b6acfcc9802823ab79d5f8b246bb523'
static=list(csv.DictReader((A/'static.local.tsv').open(),delimiter='\t'));x=np.array([int(r['gen13']) for r in static]);bucket=np.array([int(r['bucket']) for r in static]);valid=np.ones(N,bool)
for n in (40,80,160,400,800):
 p=S/f'RAW-G13-{n}K.jsonl';assert sha(p)==prior['source_hashes'][p.name];vals=[json.loads(l)['cp'] for l in p.open()];valid&=np.abs(vals)<29000
assert valid.sum()==701; exact=np.ones(N,bool);exact[[r['idx'] for r in json.loads((A/'PREPARE.json').read_text())['short_budget_rows']]]=False
keys=[r['network_symmetry_sha256'] for r in co];k64=np.array([int.from_bytes(bytes.fromhex(t)[:8],'little') for t in keys],dtype='<u8');D=B/'gen17-night/day25-crosscloud';pins={D/'claude-1114/available-claude-union-v4.u64':'89c3218445ff398a526dcb8aa38709cfde90a5edb4225bc40ac8f3cc36e3f48f',B/'compute-coordinator-20261225/BT-B-002/played-paths.u64':'b4d719032e51eb5ae74b09367a316c683753bc53e8205475a7b77a1123f1e902',B/'kaggle-partial-holdout/tierA-positions.u64':'aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd',B/'kaggle-partial-holdout/tierB-positions.u64':'0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8'};hits=np.zeros(N,bool)
for p,h in pins.items():
 assert sha(p)==h;u=np.fromfile(p,'<u8');i=np.searchsorted(u,k64);hits|=(i<len(u))&(u[np.minimum(i,len(u)-1)]==k64)
p=B/'gen17-night/static-tech-fresh-20261225/full-path-keys.txt';assert sha(p)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50';st=set(p.read_text().splitlines());hits|=np.array([k in st for k in keys]);assert hits.sum()==4 and (valid&exact&~hits).sum()==696
E=np.zeros((2,N,16),dtype=np.int32);seen=np.zeros_like(E,bool)
for r in csv.DictReader((P/'factorial.local.tsv').open(),delimiter='\t'):
 s=int(r['seed'])-1;i=int(r['id']);m=int(r['mask']);assert not seen[s,i,m];seen[s,i,m]=True;E[s,i,m]=int(r['static_cp'])
assert seen.all() and seen.size==22528
for s in (0,1):assert np.array_equal(E[s,:,0],x) and np.array_equal(E[s,:,15],[int(r[f'b500_s{s+1}']) for r in static])
layers=['l0w','l0b','l1w','l1b'];sh=np.zeros((2,N,4),dtype=np.int64)
for j in range(4):
 for m in range(16):
  if m&(1<<j):continue
  k=m.bit_count();mult=math.factorial(k)*math.factorial(3-k);sh[:,:,j]+=mult*(E[:,:,m|(1<<j)]-E[:,:,m])
assert np.array_equal(sh.sum(2),24*(E[:,:,15]-E[:,:,0]));phi=sh/24

def slope_parts(xx,Y,ww):
 ww=ww/ww.sum();mx=np.sum(ww*xx);my=np.sum(ww[:,None]*Y,axis=0);origin=(ww[:,None]*xx[:,None]*Y).sum(0)/(ww*xx*xx).sum();aff=(ww[:,None]*(xx-mx)[:,None]*(Y-my)).sum(0)/(ww*(xx-mx)**2).sum();inter=my-aff*mx;return origin,aff,inter,my

def summarize(s,mask,bootstrap=False):
 xx=x[mask].astype(float);Y=phi[s,mask];ww=w[mask];tot=E[s,mask,15]-E[s,mask,0];origin,aff,inter,mean=slope_parts(xx,Y,ww);ot,at,it,mt=slope_parts(xx,tot[:,None].astype(float),ww);assert np.allclose([origin.sum(),aff.sum(),inter.sum(),mean.sum()],[ot[0],at[0],it[0],mt[0]],atol=1e-10)
 single=np.stack([E[s,mask,1<<j]-E[s,mask,0] for j in range(4)],axis=1);resid=tot-single.sum(1);out={'n':int(mask.sum()),'full_shift_mean_cp':float(mt[0]),'full_origin_slope':float(1+ot[0]),'full_affine_slope':float(1+at[0]),'full_affine_offset_cp':float(it[0]),'nonadditivity_vs_single_layer_mae_cp':float(np.average(abs(resid),weights=ww)),'nonadditivity_max_abs_cp':int(np.max(abs(resid))),'layer':{k:{'mean_signed_cp':float(mean[j]),'mean_abs_cp':float(np.average(abs(Y[:,j]),weights=ww)),'origin_slope_change':float(origin[j]),'affine_slope_change':float(aff[j]),'affine_offset_cp':float(inter[j])} for j,k in enumerate(layers)}}
 if bootstrap:
  rng=np.random.default_rng(202612251152);g=strata[mask];ii=np.concatenate([rng.choice(np.where(g==z)[0],size=(4000,sum(g==z)),replace=True) for z in np.unique(g)],1);XX=xx[ii];YY=Y[ii,:];W=ww[ii];W=W/W.sum(1,keepdims=True);mx=(W*XX).sum(1);my=(W[:,:,None]*YY).sum(1);orig=(W[:,:,None]*XX[:,:,None]*YY).sum(1)/(W*XX*XX).sum(1)[:,None];aff=(W[:,:,None]*(XX-mx[:,None])[:,:,None]*(YY-my[:,None,:])).sum(1)/(W*(XX-mx[:,None])**2).sum(1)[:,None];inter=my-aff*mx[:,None];
  for j,k in enumerate(layers):
   for name,z in [('origin_slope_change_ci95',orig),('affine_slope_change_ci95',aff),('affine_offset_cp_ci95',inter),('mean_signed_cp_ci95',my)]:out['layer'][k][name]=np.quantile(z[:,j],[.025,.975]).tolist()
 return out
r={'job_id':'BT-A-008','scope':'actual Gen13/B500 layers in-memory counterfactuals only. All 16 masks x704 x2; no export/search/training. Exact additive Shapley score attribution descriptive only; no Elo/causal search impact or recommendation. Unknown B500 historical training membership.','n_eval':22528,'endpoints_exact':2816,'additive_identity_rows':1408,'known_path_clean_exact_n':696,'common_nonmate_n':701,'raw_static_sha256':sha(P/'factorial.local.tsv'),'driver_sha256':sha(P/'factorial'),'prior_report_sha256':sha(A/'REPORT.json'),'training_authorized':False,'seeds':{}}
for s in (0,1):
 r['seeds'][str(s+1)]={'primary':summarize(s,valid,True),'known_clean_exact':summarize(s,valid&exact&~hits,True),'by_actual_material_bucket':{str(k):summarize(s,valid&(bucket==k)) for k in range(8)},'by_stm':{k:summarize(s,valid&(stm==k)) for k in np.unique(stm)}}
(P/'REPORT.json').write_text(json.dumps(r,indent=2,sort_keys=True));print(json.dumps({s:z['primary'] for s,z in r['seeds'].items()},indent=2))
