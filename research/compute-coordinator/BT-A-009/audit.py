"""Read-only QAT/export path audit. Actual pure Python exporter extracted by AST, no torch import/training. Integer parity, NumPy fake-grid emulation and symbolic/per-example analytic gradient opportunity only; never genuine float checkpoint evidence."""
import ast,csv,hashlib,importlib.util,json,math,pathlib,struct,tempfile,types,warnings,numpy as np,chess
P=pathlib.Path(__file__).resolve().parent;B=P.parents[1];V=B/'gen17-pipeline-audit-20261225/tools';C=P/'pinned-claude';S=B/'gen17-teacher-strategy-confirm-20261225';A=P.parent/'BT-A-007';sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest();pins={V/'nnue_train.py':'9124618d4aef50fb2e74b1912df9ebd114775e4d8b9f0b0c3e5777fe6c6e9505',V/'nnue_export.py':'67a866f29b597d46b31ee6644d28d1d4f9406b7d2a793845b2fd868f9927dde0',V/'nnue_pack.py':'26bcb373825c06a922416d7607b8913109126fb4b74288adf60acb6bdef97553',C/'nnue_train.py':'3b4ba30955bb822cf3dd9b87b9f273dfc2bfad942845b3d77e8d81e316939f32',C/'nnue_export.py':'67a866f29b597d46b31ee6644d28d1d4f9406b7d2a793845b2fd868f9927dde0',C/'nnue_pack.py':'26bcb373825c06a922416d7607b8913109126fb4b74288adf60acb6bdef97553',C/'nnue.cpp':'e6b226c42b5f8cffae0c9c633be34774b5bdb555fcd539cbc89887dc9dce96cd',C/'nnue.hpp':'6e3e026490c00d27c6aba3d02ea8dd1cd668950a523aa72338687a5ff7dec958',S/'FROZEN-COHORT.jsonl':'ba570f8df0eeae08ef5c54148a2e60aad73707c997f6778931fc98b14c2b07c5',A/'REPORT.json':'f3f5971c9448f7122791c1ec1dd18e4c7b6acfcc9802823ab79d5f8b246bb523'}
for p,h in pins.items():assert sha(p)==h,(p,sha(p),h)
assert sha(V/'nnue_export.py')==sha(C/'nnue_export.py') and sha(V/'nnue_pack.py')==sha(C/'nnue_pack.py');assert 'BUILD EXIT=0' in (P/'BUILD.log').read_text();assert 'expected rejection exit=3' in (P/'CLAUDE-A3-NEGATIVE.log').read_text()
# Actual pure NumPy implementations extracted unmodified from exact exporter, without importing Torch.
def extract(file,names,namespace):
 tree=ast.parse(file.read_text());selected=[n for n in tree.body if isinstance(n,(ast.ClassDef,ast.FunctionDef)) and n.name in names];assert {n.name for n in selected}==set(names);exec(compile(ast.Module(body=selected,type_ignores=[]),str(file),'exec'),namespace);return namespace
nt=types.SimpleNamespace(NUM_FEATURES=768,NUM_FEATURES_KB=6144,BUCKETS=8,QA=255,QB=64,SCALE=400);D=255*255*64;ns=dict(np=np,nt=nt,Path=pathlib.Path,struct=struct,hashlib=hashlib,HEADER=128,QA=255,QB=64,SCALE=400,EVAL_LIMIT=20000,D=D,ACC_TERMS=40,L1_MAX=128)
ex=extract(V/'nnue_export.py',['QNet','quantise','read_btnn','write_btnn','payload_of','ref_cp'],ns);pack=extract(V/'nnue_pack.py',['pack_board','unpack_record'],dict(chess=chess,RECORD=struct.Struct('<Q16shBBI')));lr=extract(V/'nnue_train.py',['lr_at','lr_scaled'],dict(math=math))
def fn_ast(file,paths):
 t=ast.parse(file.read_text());out={}
 for path in paths:
  obj=t
  for name in path.split('.'):obj=next(x for x in obj.body if isinstance(x,(ast.FunctionDef,ast.ClassDef)) and x.name==name)
  out[path]=hashlib.sha256(ast.dump(obj,include_attributes=False).encode()).hexdigest()
 return out
paths=['decode','BTNet.grid_params','BTNet.forward','BTNet.clip_','BTNet.ft_weight','targets','predict','loss_of','evaluate_split','lr_at','lr_scaled'];v=fn_ast(V/'nnue_train.py',paths);c=fn_ast(C/'nnue_train.py',paths);ast_agreement={k:v[k]==c[k] for k in paths}
class StubTensor:
 """Only transfer adapter for actual NumPy quantise. Does not implement torch autograd or claim torch execution."""
 def __init__(self,a):self.a=np.asarray(a)
 @property
 def shape(self):return self.a.shape
 def __getitem__(self,k):return StubTensor(self.a[k])
 def detach(self):return self
 def cpu(self):return self
 def double(self):return StubTensor(self.a.astype(np.float64))
 def numpy(self):return self.a
scales={'ft.weight':255,'b0':255,'w1':64,'b1':D};attrs={'ft.weight':'w0','b0':'b0','w1':'w1','b1':'b1'}
def synthetic(layer,value):
 ar={'ft.weight':np.zeros((769,16),np.float32),'b0':np.zeros(16,np.float32),'w1':np.zeros((8,32),np.float32),'b1':np.zeros(8,np.float32)};ar[layer].flat[0]=value;return {k:StubTensor(v) for k,v in ar.items()}
roundtests=[];nonfinite=[];bounds=[]
for layer,scale in scales.items():
 vals=[]
 for q in (-3.5,-2.5,-1.5,-.5,.5,1.5,2.5,3.5):
  center=np.float32(q/scale);vals.extend([np.nextafter(center,np.float32(-np.inf)),center,np.nextafter(center,np.float32(np.inf))])
 # Exactly representable half ties for each scale, with adjacent float32 neighbours.
 marker={'ft.weight':.5,'b0':.5,'w1':.5/64,'b1':1/128}[layer]
 for sign in (-1,1):
  center=np.float32(sign*marker);vals.extend([np.nextafter(center,np.float32(-np.inf)),center,np.nextafter(center,np.float32(np.inf))])
 for x in vals:
  q=ex['quantise'](synthetic(layer,x));got=int(getattr(q,attrs[layer]).flat[0]);y=float(np.float64(x)*scale);expected=int(round(y));assert got==expected;roundtests.append({'layer':layer,'input_f32':float(x),'scaled':y,'exact_half':abs(y-math.floor(y)-.5)==0,'integer':got})
 for label,x in [('NaN',np.nan),('+Inf',np.inf),('-Inf',-np.inf),('finite_float32_max',np.finfo(np.float32).max)]:
  try:
   with warnings.catch_warnings(record=True) as wr:
    warnings.simplefilter('always'); q=ex['quantise'](synthetic(layer,x));a=int(getattr(q,attrs[layer]).flat[0]);
    with tempfile.TemporaryDirectory() as d:
     p=pathlib.Path(d)/'synthetic.bnn';ex['write_btnn'](q,p);again=ex['read_btnn'](p);after=int(getattr(again,attrs[layer]).flat[0]);
    nonfinite.append({'layer':layer,'input':label,'accepted':True,'quantized_int64':a,'serialized_reloaded_integer':after,'warnings':len(wr)})
  except (ValueError,OverflowError,AssertionError) as err:nonfinite.append({'layer':layer,'input':label,'accepted':False,'error':str(err)})
for layer,val in [('ft.weight',1.98),('b0',1.98),('w1',1.98),('ft.weight',4.0),('w1',3.0),('b1',1000.0)]:
 try:q=ex['quantise'](synthetic(layer,val));bounds.append({'layer':layer,'input':val,'accepted':True,'integer':int(getattr(q,attrs[layer]).flat[0])})
 except (ValueError,OverflowError) as err:bounds.append({'layer':layer,'input':val,'accepted':False,'error':str(err)})
# Actual reference uses truncation toward zero and final CP clipping. Test synthetic signed bias near truncation and cap.
trunc=[]
for bias in [-2147483647,-D//800,-D//400+1,-1,0,1,D//400-1,D//400,D//800,2147483647]:
 q=ex['QNet'](np.zeros((768,16),np.int16),np.zeros(16,np.int16),np.zeros((8,32),np.int16),np.array([bias]+[0]*7,dtype=np.int64));q.check_bounds();v=ex['ref_cp'](q,[],[],0);expected=max(-20000,min(20000,math.trunc(bias*400/D)));assert v==expected;trunc.append({'bias':bias,'cp':v})
files={'gen13':(B/'gen17-recovery/gen13-c0.bnn','134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'),'b500-s1':(A/'b500-s1.bnn','1e1477c1933f478c34d29931efa6a2f339cfbd6265fbe34f8d91bd0cba912e03'),'b500-s2':(A/'b500-s2.bnn','5449b19cbcdd5f7e9a3f0412c61a8901ce47bf17bcecfbd76f6fed7caec3acf5'),'deep80-s1':(P.parent/'BT-A-004/deep80-s1.bnn','41f472945cad25096c271de7c03477673f536efe568b20c58cacc16b99acc4d3'),'deep80-s2':(P.parent/'BT-A-004/deep80-s2.bnn','d08ff3f1dbf4091d2e91322450bacbffa9c02df756c59886bf43f1703e8b7946'),'n7a':(B/'gen17-recovery/n7a-mirror-seed1.bnn','1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9')};co=[json.loads(l) for l in (S/'FROZEN-COHORT.jsonl').open()];N=len(co);assert N==704;strata=np.array([r['stratum'] for r in co]);phase=np.array([r['phase'] for r in co]);pop=json.loads((S/'FROZEN-POPULATION.json').read_text())['population_game_weight'];w=np.array([pop[s]/sum(strata==s) for s in strata]);prep=json.loads((A/'PREPARE.json').read_text());assert sha(A/'fixtures.local.tsv')==prep['fixtures_sha256'];scores={}
for n in (40,80,160,400,800):
 p=S/f'RAW-G13-{n}K.jsonl';assert sha(p)==prep['source_sha256'][p.name];scores[n]=np.array([json.loads(l)['cp'] for l in p.open()]);
valid=np.logical_and.reduce([np.abs(v)<29000 for v in scores.values()]);exact=np.ones(N,bool);exact[[r['idx'] for r in prep['short_budget_rows']]]=False;assert valid.sum()==701
# Same known-path mask as A007/A008. No gold holdout claim; historical B500 training membership unknown.
keys=[r['network_symmetry_sha256'] for r in co];k64=np.array([int.from_bytes(bytes.fromhex(t)[:8],'little') for t in keys],dtype='<u8');H=B/'gen17-night/day25-crosscloud';hp={H/'claude-1114/available-claude-union-v4.u64':'89c3218445ff398a526dcb8aa38709cfde90a5edb4225bc40ac8f3cc36e3f48f',B/'compute-coordinator-20261225/BT-B-002/played-paths.u64':'b4d719032e51eb5ae74b09367a316c683753bc53e8205475a7b77a1123f1e902',B/'kaggle-partial-holdout/tierA-positions.u64':'aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd',B/'kaggle-partial-holdout/tierB-positions.u64':'0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8'};hits=np.zeros(N,bool)
for p,h in hp.items():assert sha(p)==h;u=np.fromfile(p,'<u8');ii=np.searchsorted(u,k64);hits|=(ii<len(u))&(u[np.minimum(ii,len(u)-1)]==k64)
p=B/'gen17-night/static-tech-fresh-20261225/full-path-keys.txt';assert sha(p)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50';st=set(p.read_text().splitlines());hits|=np.array([k in st for k in keys]);assert hits.sum()==4 and (valid&exact&~hits).sum()==696
# Independent board/BTDATA1 encode/decode and direct feature mapping (not actual pure-torch decoder execution).
def feature(rec,q):
 d=pack['unpack_record'](rec);pieces=d['pieces'];stm=d['stm'];pairs=[]
 for persp in [stm,1-stm]:
  own=chess.WHITE if persp==0 else chess.BLACK;ksq=next(sq for sq,p in pieces.items() if p.color==own and p.piece_type==chess.KING);o=ksq^(56*persp);mirror=bool(q.mirrored and (o&7)>=4);file=(7-(o&7)) if mirror else (o&7);bucket=(o>>4)*2+((file>>1) if q.mirrored else ((o&7)>>2));f=[]
  for sq,p in sorted(pieces.items()):f.append((bucket*768 if q.arch==2 else 0)+int(p.color!=own)*384+(p.piece_type-1)*64+(sq^(56*persp)^(7 if mirror else 0)))
  pairs.append(f)
 npm=sum((0,3,3,5,9,0)[p.piece_type-1] for p in pieces.values());b=min(7,npm//8) if q.scheme==1 else min(7,(len(pieces)-2)//4);return pairs,b

def logistic(z):return 1/(1+np.exp(-np.clip(z,-100,100)))
def weighted_avg(a,weights):return float(np.average(a,weights=weights))
def grouped_stats(arr,mask):
 ww=w[mask];return {'n':int(mask.sum()),'grid_mae_vs_integer_cp':weighted_avg(arr['grid_diff'][mask],ww),'grid_max_abs_cp':float(arr['grid_diff'][mask].max()),'accumulator_low_pct':100*weighted_avg(arr['low'][mask],ww),'accumulator_high_pct':100*weighted_avg(arr['high'][mask],ww),'accumulator_at_QA_pct':100*weighted_avg(arr['at_qa'][mask],ww),'strict_interior_pct':100*weighted_avg(arr['interior'][mask],ww),'analytic_nonzero_l0_perspective_gradient_pct':100*weighted_avg(arr['grad_l0_nonzero'][mask],ww),'analytic_mean_abs_l0_channel_grad':weighted_avg(arr['grad_l0_ma'][mask],ww),'analytic_mean_abs_l0_bias_grad':weighted_avg(arr['grad_b0_ma'][mask],ww),'analytic_mean_abs_l1_weight_grad':weighted_avg(arr['grad_l1_ma'][mask],ww),'analytic_mean_abs_l1_bias_grad':weighted_avg(arr['grad_b1_ma'][mask],ww),'score_mse_40k':weighted_avg(arr['mse40'][mask],ww),'score_mse_800k':weighted_avg(arr['mse800'][mask],ww)}
net_reports={}
for name,(p,h) in files.items():
 assert sha(p)==h;q=ex['read_btnn'](p);assert q.hidden==512;cpp=list(csv.DictReader((P/f'MAX-{name}.local.tsv').open(),delimiter='\t'));assert len(cpp)==N and all(int(r['id'])==i for i,r in enumerate(cpp));claude_match=None
 if name!='n7a':claude_match=(P/f'MAX-{name}.local.tsv').read_bytes()==(P/f'CLAUDE-{name}.local.tsv').read_bytes();assert claude_match
 # Technical idempotence of an INTEGER grid; never treat dequantized float as genuine checkpoint.
 state={ 'ft.weight':StubTensor((q.w0/255).astype(np.float32)), 'b0':StubTensor((q.b0/255).astype(np.float32)), 'w1':StubTensor((q.w1/64).astype(np.float32)), 'b1':StubTensor((q.b1/D).astype(np.float32))};again=ex['quantise'](state,q.scheme);again.mirrored=q.mirrored;again.provenance=q.provenance;assert all(np.array_equal(getattr(q,k),getattr(again,k)) for k in ('w0','b0','w1','b1'))
 with tempfile.TemporaryDirectory() as d:
  rt=pathlib.Path(d)/'roundtrip.bnn';ex['write_btnn'](again,rt);assert sha(rt)==h
 arr=collections=None;rr=[];phase_buckets=[];clip_count=0;endpoint_errors=0
 for i,r in enumerate(co):
  board=chess.Board(r['fen']);record=pack['pack_board'](board,int(scores[40][i]),255,i);(fa,fb),bucket=feature(record,q);a=q.b0+q.w0[fa].sum(axis=0);b=q.b0+q.w0[fb].sum(axis=0);low=int((a<=0).sum()+(b<=0).sum());high=int((a>=255).sum()+(b>=255).sum());atqa=int((a==255).sum()+(b==255).sum());interior=1024-low-high;v=ex['ref_cp'](q,fa,fb,bucket);z=cpp[i];assert (int(z['bucket']),int(z['score']),int(z['scalar_score']))==(bucket,v,v),(name,i,z,v);assert [int(x) for x in z['stm_features'].split(',')]==fa and [int(x) for x in z['nstm_features'].split(',')]==fb;assert sum(int(z[k]) for k in ('stm_low','nstm_low'))==low and sum(int(z[k]) for k in ('stm_high','nstm_high'))==high
  # NumPy float32 emulation of existing QAT grid forward using exact integer-grid weights, no torch/autograd execution.
  a0=(q.w0[fa].astype(np.float32)/np.float32(255)).sum(0,dtype=np.float32)+q.b0.astype(np.float32)/np.float32(255);b0=(q.w0[fb].astype(np.float32)/np.float32(255)).sum(0,dtype=np.float32)+q.b0.astype(np.float32)/np.float32(255);t=(np.concatenate([np.clip(a0,0,1)**2,np.clip(b0,0,1)**2])*(q.w1[bucket].astype(np.float32)/np.float32(64))).sum(dtype=np.float32)+np.float32(q.b1[bucket]/D);gridcp=float(np.clip(np.float64(t)*400,-20000,20000));gd=abs(gridcp-v);clip_count+=int(abs(v)==20000);assert gd<=1.1,(name,i,gd)
  # Analytic per-example gradient opportunity using strict-interior SCReLU channels; not mini-batch gradients or actual optimizer state.
  f=np.concatenate([np.clip(a/255,0,1)**2,np.clip(b/255,0,1)**2]);act=np.concatenate([a,b]);ww=q.w1[bucket]/64.;prob=float(logistic(t));tg=float(logistic(scores[40][i]/400));dout=2*(prob-tg)*prob*(1-prob);g0=dout*ww*2*np.clip(act/255,0,1)*((act>0)&(act<255));g1=dout*f;gb0=g0[:512]+g0[512:];phase_buckets.append(bucket);rr.append({'grid_diff':gd,'low':low/1024,'high':high/1024,'at_qa':atqa/1024,'interior':interior/1024,'grad_l0_nonzero':np.count_nonzero(g0)/1024,'grad_l0_ma':float(np.abs(g0).mean()),'grad_b0_ma':float(np.abs(gb0).mean()),'grad_l1_ma':float(np.abs(g1).mean()),'grad_b1_ma':abs(dout),'mse40':float((logistic(v/400)-logistic(scores[40][i]/400))**2),'mse800':float((logistic(v/400)-logistic(scores[800][i]/400))**2)})
 arr={k:np.array([r[k] for r in rr]) for k in rr[0]};bu=np.array(phase_buckets);wr={}
 for key,vals,limit in [('l0w',q.w0[:q.nf],505),('l0b',q.b0,505),('l1w',q.w1,127),('l1b',q.b1,2147483647)]:wr[key]={'n':int(vals.size),'min':int(vals.min()),'max':int(vals.max()),'at_or_above_clip_magnitude':int((np.abs(vals)>=limit).sum()),'nonzero':int(np.count_nonzero(vals))}
 net_reports[name]={'sha256':h,'arch':q.arch,'mirrored':q.mirrored,'scheme':q.scheme,'actual_cpp_scalar_avx2_python_ref_feature_parity':N,'claude_pinned_cpp_exact_match':claude_match,'integer_grid_technical_roundtrip_byte_identical':True,'output_cp_clipped_count':clip_count,'weights':wr,'primary':grouped_stats(arr,valid),'clean_exact_sensitivity':grouped_stats(arr,valid&exact&~hits),'by_phase':{s:grouped_stats(arr,valid&(phase==s)) for s in np.unique(phase)},'by_actual_material_bucket':{str(k):grouped_stats(arr,valid&(bu==k)) for k in range(8)},'max_cpp_tsv_sha256':sha(P/f'MAX-{name}.local.tsv')}
 print('PARITY',name,N,'max-grid',max(arr['grid_diff']),flush=True)
# Actual export-report metrics from genuine checkpoints as RECORDED BY CLAUDE, not independently re-run from float bytes.
paths=['deep80-s1 config','deep80-s2 config','b500-s1 export','b500-s2 export','deep80-s1 export','deep80-s2 export','b500-e1-s1 export','b500-e2-s1 export','b500-e4-s1 export'];reports={}
for i,name in enumerate(paths):
 p=P/'source-reports'/f'remote-{i}.json';j=json.loads(p.read_text());reports[name]={'sha256':sha(p),'checkpoint_reported':True,'metrics':{k:j[k] for k in ('trained_steps','fidelity_export_grid','float_vs_quantised_validation','integer_val_score_mse','plain_float_val_score_mse','qat_run','weight_ranges_q') if k in j},'config':j if i<2 else None}
 if i>=2:reports[name]['integer_mse_over_plain_mse']=j['integer_val_score_mse']/j['plain_float_val_score_mse']
# Nominal cumulative LR, not a hard update bound (AdamW adaptivity, gradients, clipping matter).
schedule={}
for name,steps in [('deep80',124),('b500',480)]:
 v=sum(lr['lr_scaled'](i,steps,3e-5,.1,0) for i in range(steps));schedule[name]={'steps':steps,'sum_lr':v,'nominal_sum_lr_in_L0_qsteps':v*255,'nominal_sum_lr_in_L1w_qsteps':v*64,'nominal_sum_lr_in_L1b_qsteps':v*D,'not_actual_weight_delta':True,'weight_decay':0}
report={'job_id':'BT-A-009','scope':'Owner #8065201938 priority source+integer audit, actual V10/Claude export and pack byte-identical; genuine trained Float checkpoints remain Claude task. No torch runtime on Dot, no training or real gradients; NumPy exporter functions actually run (tensor adapter), independent decoder + both C++ exact, NumPy fake-grid float32 emulation and symbolic/per-example strict interior STE derivative opportunity only.','pinned_source_sha256':{str(p.relative_to(B)):h for p,h in pins.items()},'torch_available':importlib.util.find_spec('torch') is not None,'trainer_ast_identical':ast_agreement,'python_rounding_test_count':len(roundtests),'rounding_exact_half_count':sum(x['exact_half'] for x in roundtests),'rounding_tests':roundtests,'synthetic_nonfinite_export_results':nonfinite,'synthetic_nonfinite_accepted':sum(x['accepted'] for x in nonfinite),'synthetic_bounds':bounds,'synthetic_trunc_clamp':trunc,'clip_scales':{'QA':255,'QB':64,'D':D,'CLIP':1.98,'L0_halfstep':0.5/255,'L1w_halfstep':0.5/64,'L1b_halfstep':0.5/D,'weight_clip_bound_round':{'l0':505,'l1w':127},'acc_provable_40terms_bound_under_clip':505+40*505},'observations':['STE expression x+(round(x.detach.float64*scale)/scale-x).detach yields identity surrogate grad; SCReLU clamp squared and sigmoid MSE can attenuate/saturate','Actual V10 and Claude trainer lr assignment overwrites every param_group lr each step; layerwise LR experiment must preserve multipliers in scheduler and checkpoint/config, not merely separate groups','V10 guarded frozen training checks isfinite(loss), ordinary training loss not explicitly finite checked; exporter lacks finite tensor checks before rint/cast, synthetic tests demonstrate behavior; not evidence actual checkpoint nonfinite','V10 and Claude exporter readback explicitly asserts w0/w1 arrays, not b0/b1; full independent roundtrip here verifies all arrays for actual nets. C++ source Claude pinned build intentionally rejects A3; MAX supports A3. Virtual clipping differs, default OFF; exported virtual feature route must fold before ordinary export, not relevant to these A2 runs.','Float-vs-integer QAT report measures plain forward not optimized by QAT; integer MSE may be lower than plain. Compare actual genuine Float checkpoints against initial dequant-grid START separately on authorized matched dev not backcalculate trained floats from BNN.'],'nominal_learning_rate_schedule':schedule,'total_actual_cpp_python_exact_cases':6*N,'total_claude_max_cross_exact_cases':5*N,'all_real_net_reports':net_reports,'claude_reported_float_metrics':reports,'cohort_common_nonmate':int(valid.sum()),'known_clean_exact':int((valid&exact&~hits).sum()),'training_authorized':False}
(P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True));print(json.dumps({'scope':report['scope'],'round_count':len(roundtests),'exact_halves':report['rounding_exact_half_count'],'nonfinite_accepted':report['synthetic_nonfinite_accepted'],'ast':ast_agreement,'nominal_lr':schedule,'nets':{k:{'primary':z['primary'],'clip':z['weights'],'claude':z['claude_pinned_cpp_exact_match']} for k,z in net_reports.items()}},indent=2),flush=True)
