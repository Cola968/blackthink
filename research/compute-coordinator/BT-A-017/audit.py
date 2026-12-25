#!/usr/bin/env python3
"""Source provenance check + synthetic stale-part audit. No real data, actual engine, or checkpoint execution."""
import ast,hashlib,json,pathlib,subprocess,sys,tempfile,types
import numpy as np
P=pathlib.Path(__file__).resolve().parent
R=json.loads((P/'SOURCE-RECEIPT.json').read_text()); pin=P/'pinned'
for f,v in R.items():
 b=(pin/f).read_bytes();assert hashlib.sha256(b).hexdigest()==v['sha256'];assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==v['blob']
# Execute only the f-string expression, not secure.py: this proves the hardcoded metadata text independent of tag/run.
secure=ast.parse((pin/'secure.py').read_text()); exprs=[n for n in ast.walk(secure) if isinstance(n,ast.JoinedStr) and any(isinstance(v,ast.Constant) and 'Teacher: Stockfish 19 labels' in str(v.value) for v in n.values)];assert len(exprs)==1
expr=compile(ast.Expression(exprs[0]),str(pin/'secure.py'),'eval');tags=['deep80-s1','deep80-s2','b500-lr3e5-s1','synthetic-unrelated-arm'];texts={k:eval(expr,{'tag':k,'commit':'SYNTHETIC_PROVENANCE_TEST','seed':1}) for k in tags};assert all('Teacher: Stockfish 19 labels' in t for t in texts.values());assert all('SYNTHETIC_PROVENANCE_TEST' in t for t in texts.values())
# Pinned intended own-label chain and legacy night3 separate directory/w names.
n3=(pin/'night3.sh').read_text();n4=(pin/'night4.sh').read_text();n8=(pin/'night8.sh').read_text();recipe=json.loads((pin/'elite-b.json').read_text())
assert 'sf_label.py $S/sf19/sf19' in n3 and 'secure.py $W' in n3 and 'W=$G/w' in n3
assert 'W=$G/e' in n4 and 'own_label.py $TE $G/nets/gen13-c0.bnn' in n4 and 'lab train d20 20000 0:25' in n4 and '$E/t/b20.btd' in n4 and 'secure.py $W' in n4
assert 'W=$G/e' in n8 and 'own_label.py $TE $G/nets/gen13-c0.bnn' in n8 and '--nodes 80000' in n8 and '$E/t/d80.btd' in n8 and '$E/d20/part-000$i.npy' in n8
assert recipe['arms']['b500-lr3e5']['sources']==[['$G17/elite/t/b20.btd',495000]] and recipe['validation']=='$G17/elite/t/val20k.btd'
# Execute only the actual work() function AST. Poison engine launch to guarantee no real engine/labeling.
label=ast.parse((pin/'own_label.py').read_text());func=[n for n in label.body if isinstance(n,ast.FunctionDef) and n.name=='work'];assert len(func)==1
never=[]
def no_launch(*a,**k):never.append(True);raise AssertionError('engine forbidden in synthetic test')
ns={'subprocess':types.SimpleNamespace(Popen=no_launch),'np':np}
exec(compile(ast.Module(body=func,type_ignores=[]),str(pin/'own_label.py'),'exec'),ns)
# Temporary synthetic invalid-board records, used ONLY to demonstrate array indexing. They are never used as chess data.
with tempfile.TemporaryDirectory(prefix='bt-provenance-synthetic-') as td:
 p=pathlib.Path(td);parts=p/'parts';parts.mkdir();f=parts/'part-00000.npy';npy=np.zeros((1,6),np.int16);npy[0,0]=100;np.save(f,npy)
 stale=[]
 for name,engine,net,src,nodes,index,bytes_override in [('changed_engine','MISSING-E1','MISSING-N','MISSING-R',20000,None,None),('changed_net','MISSING-E2','MISSING-N2','MISSING-R',20000,None,None),('changed_source','MISSING-E2','MISSING-N2','MISSING-R2',20000,None,None),('changed_nodes','MISSING-E2','MISSING-N2','MISSING-R2',80000,None,None),('changed_row_index','MISSING-E2','MISSING-N2','MISSING-R2',80000,'MISSING-INDEX',None),('corrupt_npy','MISSING-E2','MISSING-N2','MISSING-R2',80000,'MISSING-INDEX',b'NOT AN NPY FILE')]:
  if bytes_override:f.write_bytes(bytes_override)
  b=f.read_bytes();answer=ns['work']((engine,net,src,parts,nodes,0,index));assert answer==(0,0,0.0) and f.read_bytes()==b
  stale.append({'case':name,'existing_part_silently_skipped':True,'returns':list(answer),'file_unchanged':True})
 assert not never
 # Make 20k+2 invalid synthetic 32-byte rows; index sentinel sits in bytes16:20.
 N=20002;d=np.zeros((N,32),np.uint8);ids=np.arange(N,dtype='<u4');d[:,16:20]=ids.view(np.uint8).reshape(-1,4);d[:,24:26]=(np.arange(N,dtype=np.int16)%17).astype('<i2').view(np.uint8).reshape(-1,2)
 d[:,26]=255;d[:,27]=(ids%2).astype(np.uint8);rows=p/'NO_CHESS_DATA_SYNTHETIC.btd';d.tofile(rows)
 expected_scores=(np.arange(N,dtype=np.int32)%997+10).astype(np.int16)
 def label_rows(indices):
  zz=np.zeros((len(indices),6),np.int16);zz[:,0]=expected_scores[indices];return zz
 def test(name,short,index=None):
  prefix=np.array([0],dtype=int) if short else np.arange(20000,dtype=int)
  suffix=np.arange(20000,N,dtype=int)
  order=np.arange(N,dtype=int) if index is None else index
  np.save(parts/'part-00000.npy',label_rows(order[prefix]));np.save(parts/'part-00001.npy',label_rows(order[suffix]))
  out=p/(name+'.btd');cmd=[sys.executable,str(pin/'own_targets.py'),str(rows),str(parts),str(out)]
  if index is not None:
   idx=p/'index.npy';np.save(idx,index);cmd+=['--index',str(idx)]
  r=subprocess.run(cmd,capture_output=True,text=True,timeout=30);assert r.returncode==0,(r.stderr,r.stdout)
  raw=np.fromfile(out,np.uint8).reshape(-1,32);attached=raw[:,16:20].copy().view('<u4').reshape(-1);scores=raw[:,24:26].copy().view('<i2').reshape(-1)
  intended=order[np.concatenate([prefix,suffix])];mismatch=int(np.sum(attached!=intended));assert np.array_equal(scores,expected_scores[intended]);assert mismatch==(2 if short else 0)
  info=json.loads(out.with_suffix('.json').read_text());assert info['rows']==len(attached) and info['sha256']==hashlib.sha256(raw.tobytes()).hexdigest()
  return {'test':name,'exitcode':r.returncode,'expected_part0_rows':20000,'actual_part0_rows':len(prefix),'part1_rows':len(suffix),'output_rows':len(attached),'misattached_row_ids':mismatch,'last_two_intended_row_ids':intended[-2:].tolist(),'last_two_actual_row_ids':attached[-2:].tolist(),'output_report_generated':True,'reported_hash_matches_bytes':True}
 baseline=test('synthetic_complete',False);short=test('synthetic_short_first',True);reverse=np.arange(N-1,-1,-1,dtype=np.int64);indexed=test('synthetic_short_first_indexed',True,reverse)
report={'job_id':'BT-A-017','scope':'Byte-pinned source audit; actual AST template and existing-part early return and actual target conversion executed only on synthetic invalid-chess sentinel arrays. No real labeling, engine, user dataset, training, or checkpoint access.','sources':R,'secure_template_test_tags':tags,'secure_template_hardcodes_stockfish_for_all_tags':True,'source_intended_provenance':{'legacy_night3':'SF19 in $G/w and $G/lab; calls same secure.py','night4':'Own Gen13 teacher for b20.btd and val20k; $G/e and $G/elite; calls same secure.py','night8':'Own Gen13 PGO teacher for d80.btd; reused d20 parts in d20s; $G/e; intended shared own validation','actual_historical_label_bytes_verified':False},'stale_part_reuse':stale,'engine_invocations':len(never),'synthetic_target_tests':[baseline,short,indexed],'new_train_authorized':False,'conclusion':'RESTORE Stockfish wording is a false universal metadata template; not independent evidence that the actual GEN17 own-teacher runs used SF. Actual raw producer provenance remains unverified. Existing part path alone can skip even missing source/engine/net or corrupt NPY; own_targets short non-final part silently misattaches subsequent labels with valid output SHA. Cannot infer this happened historically; require actual per-part lengths, source/order/index/engine/net/recipe/actual-node metadata+hashes, complete coverage and explicit matching before release.'}
(P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps({k:report[k] for k in ('secure_template_hardcodes_stockfish_for_all_tags','stale_part_reuse','engine_invocations','synthetic_target_tests','new_train_authorized')},indent=2));print('REPORT SHA256',hashlib.sha256((P/'REPORT.json').read_bytes()).hexdigest())
