#!/usr/bin/env python3
'''Assemble five identical-position BTDATA1 teacher arms, common devval, raw and WDL sensitivity.
No protected reference rows/labels are read beyond key and game exclusion. No training release.
'''
import argparse,collections,hashlib,json,sys,struct
from pathlib import Path
D=Path(__file__).resolve().parent;ROOT=D.parent;sys.path[:0]=[str(ROOT/'blackthink-audit/.deps'),str(ROOT/'kaggle-pilot-source/tools')]
import chess,nnue_pack as pk
from sf_uci import finalize,target_cp,CAPS

def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def jl(p):
 with p.open() as f:
  for line in f: yield json.loads(line)
def write(p,obj):
 with p.open('x') as f:f.write(json.dumps(obj,sort_keys=True,indent=2)+'\n')
def raw_target(x):
 if x['mate'] is not None:
  need(x['mate']!=0,'terminal mate');return 1000 if x['mate']>0 else -1000
 need(isinstance(x['cp'],int),'raw normalized SF CP');return max(-1000,min(1000,x['cp']))
def audit_chunks(chunks,rows,expected_caps,cohortsha,status):
 results={};ids=set();receipts=[];cost=collections.Counter();spent=collections.Counter();unknown=False
 for d in chunks:
  p=d/'RECEIPT.json';r=read(p);need(r['status']==status and r['cohort_sha256']==cohortsha and tuple(r['caps'])==expected_caps and sha(d/'LABELS.jsonl')==r['ledger_sha256'],'chunk receipt')
  ids.add((r['binary_sha256'],r['build_receipt_sha256']));local={};n=collections.Counter();lo=r['start'];hi=lo+r['count'];need(0<=lo<hi<=len(rows),'chunk extent')
  for x in jl(d/'LABELS.jsonl'):
   i=x['row'];cap=x['requested_cap'];k=(i,cap);need(lo<=i<hi and cap in expected_caps and k not in results and k not in local,'label coverage');b=rows[i];need(x['key']==b['network_symmetry_sha256'] and x.get('game_id',b['game_id'])==b['game_id'],'row identity')
   v=finalize(x['raw_uci'],cap,chess.Board(b['fen']),x['uci_requested_nodes']);need(all(x[t]==z for t,z in json.loads(json.dumps(v)).items()),'exact runtime telemetry')
   local[k]=(raw_target(x),target_cp(x['wdl'],x['mate']),hashlib.sha256(json.dumps(x['raw_uci'],separators=(',',':')).encode()).digest());n[cap]+=x['actual_nodes']
  need(len(local)==r['count']*len(expected_caps) and {str(k):v for k,v in n.items()}==r['actual_nodes'],'exact label count / nodes')
  if 'attempts_sha256' in r:
   need(sha(d/'ATTEMPTS.jsonl')==r['attempts_sha256'],'attempt ledger hash');seen=set();sc=collections.Counter()
   for z in jl(d/'ATTEMPTS.jsonl'):
    k=(z['row'],z['requested_cap']);need(k in local,'attempt outside chunk');tele=[int(s.split()[-1]) for s in z['raw_uci'] if s.startswith('info string bt_actual_nodes ')];need(tele==[z['actual_nodes']] and z['actual_nodes']>0,'exact attempt nodes');sc[k[1]]+=z['actual_nodes']
    if z['status']=='ACCEPTED':
     need(k not in seen and z['actual_nodes']<=k[1] and hashlib.sha256(json.dumps(z['raw_uci'],separators=(',',':')).encode()).digest()==local[k][2],'accepted attempt join');seen.add(k)
    else:need(z['status']=='OVERRUN' and z['actual_nodes']>k[1],'unaccounted attempt failure')
   need(len(seen)==len(local) and {str(k):v for k,v in sc.items()}==r['known_total_actual_nodes_including_retries'],'attempt cost');spent.update(sc);unknown|=r['unknown_legacy_failed_attempt_cost']
  else:spent.update(n);unknown=True # v2 has no rejected-attempt ledger, conservative
  results.update({k:v[:2] for k,v in local.items()});cost.update(n);receipts.append({'start':lo,'count':r['count'],'receipt_sha256':sha(p),'label_ledger_sha256':r['ledger_sha256']})
 need(len(ids)==1 and len(results)==len(rows)*len(expected_caps),'incomplete cohort or mixed teacher');need(len(receipts)==len(chunks),'receipt count')
 return results,{'receipts':sorted(receipts,key=lambda r:r['start']),'accepted_nodes':dict(cost),'known_nodes_including_retry':dict(spent),'unknown_failed_legacy_cost':unknown,'binary_and_build_sha256':list(next(iter(ids)))}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cohort',type=Path,required=True);p.add_argument('--cohort-sha',required=True);p.add_argument('--devval',type=Path,required=True);p.add_argument('--devval-sha',required=True);p.add_argument('--chunk',type=Path,action='append',required=True);p.add_argument('--devval-chunk',type=Path,action='append',required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--wdl-sensitivity',action='store_true');a=p.parse_args();need(not a.out.exists(),'output exists')
 c=a.cohort/'COHORT_RECEIPT.json';v=a.devval/'DEVVAL_RECEIPT.json';need(sha(c)==a.cohort_sha and sha(v)==a.devval_sha,'frozen receipts');cr=read(c);vr=read(v)
 need(vr['cohort_sha256']==a.cohort_sha and vr['status']=='FROZEN_RESEARCH_DEVVAL_ONLY' and not cr['train_authorization'] and not vr['train_authorization'],'research gates')
 tr=a.cohort/'TRAIN.jsonl';dv=a.devval/'DEVVAL.jsonl';ref=a.cohort/'REFERENCE_RESERVED.jsonl';need(sha(tr)==cr['train_sha256'] and sha(dv)==vr['devval_sha256'] and sha(ref)==cr['reference_sha256'],'frozen data bytes')
 train=list(jl(tr));val=list(jl(dv));need(len(train)==cr['train_count'] and len(val)==vr['devval_count'],'row counts')
 tk={x['network_symmetry_sha256'] for x in train};vk={x['network_symmetry_sha256'] for x in val};tg={x['game_id'] for x in train};vg={x['game_id'] for x in val}
 rk=set();rg=set()
 for r in jl(ref):rk.add(r['network_symmetry_sha256']);rg.add(r['game_id'])
 need(len(tk)==len(train) and len(vk)==len(val) and not tk&vk and not tg&vg and not rk&(tk|vk) and not rg&(tg|vg),'train/devval/reserve position/game overlap')
 # finalize uses registered CAPS; devval single 20k is already allowed.
 tl,tproof=audit_chunks(a.chunk,train,tuple(CAPS),a.cohort_sha,'COMPLETE_SF19_LABEL_CHUNK_RESEARCH_ONLY')
 vl,vproof=audit_chunks(a.devval_chunk,val,(20000,),a.devval_sha,'COMPLETE_SF19_COMMON_DEVELOPMENT_VALIDATION_ONLY')
 need(tproof['binary_and_build_sha256']==vproof['binary_and_build_sha256'],'teacher mismatch')
 # Primary raw CP: preserves official normalized CP, clipping only extremes. Prior 32,628 training-only audit showed WDL saturation >72%. No calibration learned from reserved data.
 a.out.mkdir();manifests={};policies=[('A_classic40k',None,0)]+[(f'{x}_sf{cap}_rawcp',cap,0) for x,cap in zip('BCDE',CAPS)]
 if a.wdl_sensitivity:policies += [('C_sf5000_wdl_sensitivity',5000,1),('D_sf10000_wdl_sensitivity',10000,1)]
 rawval=b''.join(pk.pack_board(chess.Board(x['fen']),vl[i,20000][0],pk.wdl_of(x['result_stm']),x['game_id']) for i,x in enumerate(val));otherhash=None
 for name,cap,policy in policies:
  d=a.out/name;d.mkdir();t=d/'train-000.btd';f=d/'validation-000.btd'
  with t.open('xb') as fd:
   for i,x in enumerate(train):fd.write(pk.pack_board(chess.Board(x['fen']),x['score_cp'] if cap is None else tl[i,cap][policy],pk.wdl_of(x['result_stm']),x['game_id']))
  with f.open('xb') as fd:fd.write(rawval)
  m={'schema':1,'format':'BTDATA1','record_bytes':32,'label_source':name,'dedup':'network','rows':{'train':len(train),'validation':len(val)},'files':[{'file':t.name,'split':'train','rows':len(train),'sha256':sha(t)},{'file':f.name,'split':'validation','rows':len(val),'sha256':sha(f)}],'source_manifest_sha256':a.cohort_sha,'devval_receipt_sha256':a.devval_sha,'research_only':True,'train_authorization':False,'label_note':'raw Stockfish normalized centipawns are not exactly same-scale expected scores; mate/sign clipped at 1000; WDL variant separate; common raw SF20k development validation'}
  write(d/'manifest.json',m);need(pk.verify_pack(d)['rows']==m['rows'],'BTDATA1 pack verification')
  b=t.read_bytes();hh=hashlib.sha256();
  for i in range(0,len(b),32):hh.update(b[i:i+24]);hh.update(b[i+26:i+32])
  keyhash=hh.hexdigest();need(otherhash is None or otherhash==keyhash,'nonlabel bytes differ');otherhash=keyhash
  manifests[name]={'manifest_sha256':sha(d/'manifest.json'),'train_sha256':sha(t),'validation_sha256':sha(f),'nonlabel_sha256':keyhash}
 receipt={'status':'COMPLETE_SF19_MATCHED_RESEARCH_PACKS_NOT_TRAIN_AUTHORIZED','train':len(train),'development_validation':len(val),'sealed_reference_excluded':True,'train_devval_reference_position_and_game_overlap':0,'full_holdout_and_cross_cloud_pending':True,'train_authorization':False,'cohort_sha256':a.cohort_sha,'devval_sha256':a.devval_sha,'teacher':tproof,'validation_teacher':vproof,'manifests':manifests,'same_position_game_WDL_bytes':True,'common_validation_sha256':hashlib.sha256(rawval).hexdigest(),'label_policy_primary':'raw official normalized SF cp clipped ±1000; no mapping calibration using reserved reference','optional_wdl_sensitivity':a.wdl_sensitivity,'research_only':True}
 write(a.out/'STATUS.json',receipt);print('MATCHED_ASSEMBLY_SHA256',sha(a.out/'STATUS.json'),flush=True)
if __name__=='__main__':main()
