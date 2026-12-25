#!/usr/bin/env python3
"""Read-only technical audit: original FEN/history vs reconstructed BTDATA1 state; frozen existing devval; never train/create BTDATA1/network."""
from pathlib import Path
import hashlib, json, collections, math, sys, subprocess, re
import numpy as np
import chess
P=Path(__file__).resolve().parent; ROOT=P.parent; NIGHT=ROOT/'gen17-night'
NET=ROOT/'gen17-recovery/gen13-c0.bnn'; ENGINE=ROOT/'gen17-gpu-prep/q3-max-portable'; COMPARE=NIGHT/'teacher_compare'
SHA=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert SHA(NET)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
def rows(p):return [json.loads(l) for l in p.open()]
def load(directory):return rows(NIGHT/directory/'FROZEN-COHORT.jsonl')
D='GEN17-DEEP-TEACHER-10K-QUARANTINE'; DS='GEN17-DEEP-STAGED-10K-QUARANTINE'
def reconstruct(b):
 c=chess.Board(None);c.set_piece_map(b.piece_map());c.turn=b.turn;c.castling_rights=chess.BB_CORNERS;c.castling_rights=c.clean_castling_rights();return c

def state_audit(data):
 counts=collections.Counter(); examples=[]; strata=collections.defaultdict(list)
 for r in data:
  b=chess.Board(r['fen']);c=reconstruct(b); assert b.board_fen()==c.board_fen() and b.turn==c.turn
  orig=set(b.legal_moves); rebuilt=set(c.legal_moves)
  wrong_castling=b.castling_rights!=c.castling_rights
  wrong_ep=b.has_legal_en_passant()
  if wrong_castling:counts['castling_rights_differ']+=1
  if wrong_ep:counts['legal_ep_lost']+=1
  if b.halfmove_clock:counts['halfmove_nonzero']+=1
  if b.halfmove_clock>=30:counts['halfmove_ge30']+=1
  if b.halfmove_clock>=80:counts['halfmove_ge80']+=1
  if b.fullmove_number!=1:counts['fullmove_number_reset']+=1
  if orig!=rebuilt:
   counts['legal_move_sets_differ']+=1
   extra=rebuilt-orig;missing=orig-rebuilt
   if extra:counts['extra_legal_moves_in_reconstruction']+=1
   if missing:counts['missing_legal_moves_in_reconstruction']+=1
   if any(c.is_castling(m) for m in extra):counts['illegal_castling_added']+=1
   if any(b.is_en_passant(m) for m in missing):counts['legal_ep_removed']+=1
   if r['bestmove'] and chess.Move.from_uci(r['bestmove']) not in rebuilt:counts['original_teacher_bestmove_missing']+=1
  if wrong_castling or wrong_ep:
   cat='legal_set_delta' if orig!=rebuilt else 'rights_delta_only'; strata[cat].append((r,c.fen(en_passant='legal')))
  if wrong_castling or wrong_ep or b.halfmove_clock>=30:counts['materially_different_rule_state_proxy']+=1
 return dict(rows=len(data),counts=counts),strata

def search_ab(data):
 # Frozen deterministic subset, not comparative teacher depth research; exact versus reconstructed rules at identical 40k.
 samples=[]
 for cat, cohort in data.items():
  cohort=sorted(cohort,key=lambda q:hashlib.sha256(('STATE-AUDIT-V1:'+q[0]['network_symmetry_sha256']).encode()).digest())
  samples.extend((cat,r,c) for r,c in cohort[:64])
 out=[]; fs=[]
 for name in ['exact','reconstruct']:
  f=P/f'PRIVATE-STATE-{name}.txt';f.write_text(''.join((r['fen'] if name=='exact' else c)+'\n' for _,r,c in samples));fs.append(f)
  proc=subprocess.run([str(COMPARE),str(f),'40000','0','1',str(NET)],check=True,capture_output=True,text=True)
  rec=[]
  for line in proc.stdout.strip().splitlines()[1:]:
   i,n,d,m,s,ns=line.split('\t');rec.append((int(i),int(n),int(d),m,int(s),int(ns)))
  assert len(rec)==len(samples) and [x[0] for x in rec]==list(range(len(samples)))
  out.append(rec)
 results={};bad=0; raw=[]
 for (cat,r,c),a,b in zip(samples,*out):
  if a[1]!=40000 or b[1]!=40000:bad+=1;continue
  orig=chess.Board(r['fen']);fake=chess.Board(c);raw.append((cat,a,b,b[3] not in {m.uci() for m in orig.legal_moves}))
 for cat in sorted(set(x[0] for x in raw))+['all']:
  z=[(a,b,bad) for g,a,b,bad in raw if cat in (g,'all')]
  non=[abs(a[4]-b[4]) for a,b,bad in z if max(abs(a[4]),abs(b[4]))<30000]
  results[cat]={'pairs':len(z),'both_nonmate':len(non),'mae_cp':float(np.mean(non)) if non else None,'max_abs_cp':int(max(non)) if non else None,'ge50cp':sum(x>=50 for x in non),'ge100cp':sum(x>=100 for x in non),'bestmove_diff':sum(a[3]!=b[3] for a,b,_ in z),'synthetic_bestmove_illegal_in_true_state':sum(c for a,b,c in z),'actual_nodes':sum(a[1]+b[1] for a,b,_ in z)}
 return dict(sampled=len(samples),nonexact_rejected=bad,results=results,cohort_sha256=[SHA(f) for f in fs],driver_sha256=SHA(COMPARE),note='Both fresh hash, FEN-only search; changes include guessed castling, lost ep, reset halfmove, no prior move history in either arm. Deliberately affected sample; not population rate or Elo.')

def paired_identity(directory):
 base=NIGHT/directory;a=rows(base/'RAW-40000.jsonl');b=rows(base/'RAW-160000.jsonl');assert len(a)==len(b)==10000
 def valid(x):return abs(x['cp'])<30000 and x['move'] not in ('0000','(none)')
 A=np.array([x['idx'] for x in a if valid(x)]);B=np.array([x['idx'] for x in b if valid(x)])
 rng=np.random.default_rng(1); n=9800; assert min(len(A),len(B))>=n
 AA=A[np.sort(rng.choice(len(A),n,replace=False))]; BB=B[np.sort(np.random.default_rng(1).choice(len(B),n,replace=False))]
 return dict(valid_40k=len(A),valid_160k=len(B),intersection=len(np.intersect1d(A,B)),asymmetric_rows=len(np.setxor1d(A,B)),independent_same_seed_9800_overlap=len(np.intersect1d(AA,BB)),paired_membership_exact=bool(np.array_equal(AA,BB)),source_arrays_sha256=[SHA(base/'RAW-40000.jsonl'),SHA(base/'RAW-160000.jsonl')],note='Mate/missing proxy only; not Claude actual membership. The 160k arm is an analogue of independent validity filtering; strict exact-node/CP limits would reject additional rows.')

def schedule_plan(rows,visits,batch,lr):
 epochs=max(1,round(visits/rows)); steps=rows//batch*epochs; x=lr*np.array([(.1+.9*.5*(1+math.cos(math.pi*i/steps))) for i in range(steps)]); s=float(x.sum()); return dict(rows=rows,epochs=epochs,batch=batch,planned_visits_proxy=rows*epochs,actual_full_batch_visits=steps*batch,steps=steps,lr=lr,integrated_nominal_lr=s,ft_halfgrid=0.5/255,w1_halfgrid=0.5/64,ft_budget_over_halfgrid=s*510,w1_budget_over_halfgrid=s*128,ema_099_start_weight=.99**steps)

def qnet():
 d=NET.read_bytes();assert hashlib.sha256(d[:56]+d[88:120]+d[128:]).digest()==d[56:88];p=d[128:];o=0;w0=np.frombuffer(p,'<i2',6144*512,o).reshape(6144,512).astype(np.int64);o+=6144*512*2;b0=np.frombuffer(p,'<i2',512,o).astype(np.int64);o+=1024;w1=np.frombuffer(p,'<i2',8*1024,o).reshape(8,1024).astype(np.int64);o+=8*1024*2;b1=np.frombuffer(p,'<i4',8,o).astype(np.int64);return w0,b0,w1,b1

def calc_static(b,q):
 w0,b0,w1,b1=q; arrays=[];npm=0
 for persp in [b.turn,not b.turn]:
  ko=b.king(persp)^(0 if persp else 56);bucket=(ko>>4)*2+((ko&7)>>2)
  idx=[bucket*768+(0 if p.color==persp else 384)+(p.piece_type-1)*64+(sq^(0 if persp else 56)) for sq,p in b.piece_map().items()]
  arrays.append(b0+w0[idx].sum(0))
 npm=sum({chess.KNIGHT:3,chess.BISHOP:3,chess.ROOK:5,chess.QUEEN:9}.get(p.piece_type,0) for p in b.piece_map().values());ob=min(7,npm//8)
 a=np.concatenate(arrays);s=int((np.clip(a,0,255)**2*w1[ob]).sum()+b1[ob])*400;cp=(1 if s>=0 else -1)*(abs(s)//(255*255*64)); return max(-20000,min(20000,cp)),ob,int(np.sum(a<=0)),int(np.sum(a>=255))

def sig(cp):return 1/(1+np.exp(-np.asarray(cp)/400))
def statdev(data):
 p=NIGHT/'GEN17-DEEP-DEVVAL-REFERENCE-1250-TECHNICAL';frozen=json.loads((p/'FROZEN-INDEX.json').read_text())['indices'];assert len(frozen)==1250
 maps={n:{x['idx']:x for x in rows((p if n in (80000,400000) else NIGHT/D)/f'RAW-{n}.jsonl')} for n in (40000,80000,160000,400000)}
 q=qnet(); assert len(data)==10000; rec=[]
 for i in frozen:
  r=data[i]; assert r['index']==i
  a,ob,lo,hi=calc_static(chess.Board(r['fen']),q);cp=[maps[n][i]['cp'] for n in (40000,80000,160000,400000)];assert all(abs(z)<30000 for z in cp)
  rec.append((a,ob,lo,hi,*cp))
 # Engine parity crosscheck on 32 preexisting dev positions.
 cmd='uci\nsetoption name EvalFile value '+str(NET)+'\nisready\n'+''.join('position fen '+data[i]['fen']+'\neval\n' for i in frozen[:32])+'quit\n'; s=subprocess.check_output([str(ENGINE)],input=cmd,text=True);actual=[int(x) for x in re.findall(r'info string eval (-?\d+) \(side to move, NNUE\)',s)]; assert actual==[v[0] for v in rec[:32]],(actual,[v[0] for v in rec[:32]])
 z=np.array(rec);a=z[:,0];ref=z[:,-1];deltas={}
 for i,name in enumerate(('static','40k','80k','160k')):
  cp=a if i==0 else z[:,3+i]; err=cp-ref; deltas[name]={'mae_cp':float(np.mean(abs(err))),'rmse_cp':float(np.sqrt(np.mean(err**2))),'sigmoid_mse':float(np.mean((sig(cp)-sig(ref))**2)),'sign_conflicts':int(np.sum(cp*ref<0))}
 buckets={}
 for bucket in range(8):
  zz=z[z[:,1]==bucket]; buckets[str(bucket)]={'rows':len(zz)}
  if len(zz): buckets[str(bucket)].update(static_to_400k_mae=float(np.mean(abs(zz[:,0]-zz[:,-1]))),clip_low_frac=float(zz[:,2].mean()/1024),clip_high_frac=float(zz[:,3].mean()/1024))
 grad={};p0=sig(a);r40=z[:,4];r160=z[:,6];deep=sig(ref); g40=2*(p0-sig(r40))*p0*(1-p0);g160=2*(p0-sig(r160))*p0*(1-p0);gdeep=2*(p0-deep)*p0*(1-p0)
 for mask,name in [(np.ones(len(z),bool),'all'),(abs(ref)<100,'abs_ref_lt100'),(abs(ref)>=500,'abs_ref_ge500'),(abs(ref)>=1000,'abs_ref_ge1000'),(abs(r40-r160)>=100,'40_160_disagree_ge100')]:
  if not mask.any():continue
  grad[name]={'rows':int(mask.sum()),'mean_abs_derivative_static_to_40k':float(abs(g40[mask]).mean()),'mean_abs_derivative_static_to_160k':float(abs(g160[mask]).mean()),'mean_abs_derivative_static_to_400k':float(abs(gdeep[mask]).mean()),'40k_direction_opposite_ref':int(np.sum(g40[mask]*gdeep[mask]<0)),'160k_direction_opposite_ref':int(np.sum(g160[mask]*gdeep[mask]<0)),'40k_mean_abs_grad_error_vs_400k':float(abs(g40[mask]-gdeep[mask]).mean()),'160k_mean_abs_grad_error_vs_400k':float(abs(g160[mask]-gdeep[mask]).mean())}
 return dict(rows=len(z),unique_games=len({data[i]['game_id'] for i in frozen}),exact_integer_static_engine_crosscheck=32,static_net_sha256=SHA(NET),reference_engine_sha256=SHA(ENGINE),same_engine_reference_deltas=deltas,buckets=buckets,gradient_proxy=grad,cohort_sha256=SHA(NIGHT/D/'FROZEN-COHORT.jsonl'),reference_sha256=SHA(p/'RAW-400000.jsonl'),note='No optimizer/gradient backpropagation or network changes. Analytic loss derivative wrt output logit, and 400k same-engine search as technical proxy only.')

if __name__=='__main__':
 a=load(D);b=load(DS); aa,s=state_audit(a);bb,_=state_audit(b)
 result={'status':'TECHNICAL_DIAGNOSTIC_ONLY_NO_TRAIN_OR_AUTHORIZATION','state_reconstruction':{D:aa,DS:bb},'state_search_ab':search_ab(s),'paired_identity':{D:paired_identity(D),DS:paired_identity(DS)},'schedule_sensitivity':[schedule_plan(n,v,ba,l) for n,v,ba in [(255000,1_000_000,8192),(495000,4_000_000,8192),(2_500_000,2_500_000,8192),(250000,250000,4096),(250000,250000,1024),(250000,250000,256)] for l in [1e-5,2e-5,3e-5,5e-5]],'static_devval':statdev(a)}
 (P/'PIPELINE-TECHNICAL-REPORT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps(result,indent=2,sort_keys=True))
