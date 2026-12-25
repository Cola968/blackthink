import json,hashlib,sys,math,pathlib,collections
import numpy as np
import chess
ROOT=pathlib.Path('.'); D=ROOT/'day25-expansion'; T=ROOT/'gen17-pipeline-audit-20261225/tools';sys.path.insert(0,str(T));import nnue_export as ex
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
readj=lambda p:[json.loads(s) for s in p.open() if s.strip()]
refp=D/'agent05-v3-normal-devref200k/DEV-REFERENCE.jsonl';refs=readj(refp);assert len(refs)==716==len({r['game_id'] for r in refs}) and sha(refp)=='b15199f98c45dc4ab7ab43bbd9eb7fac4dd434b28bc0ef687bac35d90a7fcb7f'
files={'ref':refp,'source':D/'agent05-v3-normal/FROZEN-SOURCE-ROWS.jsonl','history':D/'agent05-v3-normal-20k/FULL-HISTORY.jsonl','20':D/'agent05-v3-normal-20k/LABELS.jsonl','40':D/'agent05-v3-full40k/LABELS40.jsonl','paired':D/'agent05-v3-full40k/PAIRED-ORDER.jsonl','admitted':D/'agent05-v3-normal-admitted/ROWS.jsonl','gate':D/'agent01-nnue/e081-night-h512/ACTUAL-MATCHED-DEV-RESULT.json','lease':D/'agent01-nnue/e081-night-h512/ACTUAL-MATCHED-DEV-LEASE.json'}
rows={k:{r['id']:r for r in readj(files[k])} for k in ('source','history','20','40','paired','admitted')};g=[];a=[];b=[];c=[];m=[]
for r in refs:
 i=r['id'];s,h,u,v,p,ad=[rows[k][i] for k in ('source','history','20','40','paired','admitted')];assert s['split']==h['split']==p['split']==ad['split']=='validation' and s['fen']==h['true_fen']==r['fen'] and s['game_sha256']==p['game_id']==h['game_sha256']==r['game_id']==ad['game_id'] and u['actual_nodes']==20000 and v['actual_nodes']==40000 and r['actual_nodes']==200000 and u['status']==v['status']=='accepted'; board=chess.Board(r['fen']);assert board.is_valid(); k=len(board.piece_map()); npm=sum(len(board.pieces(pt,x))*w for x in (True,False) for pt,w in ((2,3),(3,3),(4,5),(5,9)));m.append((s['phase'],s['stm'],str(k),npm));a.append(u['score']);b.append(v['score']);c.append(r['cp'])
run=D/'agent01-nnue/AG01-V3-MATCHED20K40K';nets={'Gen13':ROOT/'gen17-recovery/gen13-c0.bnn',**{f'{s}-{n}':run/f'seed{s}-teacher{n}'/'final-research.bnn' for s in (79,83) for n in (20000,40000)}}
lease=json.loads(files['lease'].read_text());assert [sha(nets[f'{s}-{n}']) for s in (79,83) for n in (20000,40000)]==lease['bnns'] and sha(nets['Gen13'])=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
x={k:np.array([ex.ref_cp_fen(ex.read_btnn(p),r['fen']) for r in []]) for k,p in []}
for k,p in nets.items():q=ex.read_btnn(p);x[k]=np.array([ex.ref_cp_fen(q,r['fen']) for r in refs],dtype=float);del q
x.update(T20=np.array(a,dtype=float),T40=np.array(b,dtype=float),T200=np.array(c,dtype=float));ref=x['T200'];cl=lambda a:np.clip(a,-1000,1000);sig=lambda a:1/(1+np.exp(-cl(a)/400));nz=lambda a:float(np.mean(a));cor=lambda v,w: float(np.corrcoef(v,w)[0,1]) if np.std(v)*np.std(w)>0 else None
E={k:np.abs(v-ref) for k,v in x.items()};dT=x['T40']-x['T20'];dS=((x['79-40000']-x['79-20000'])+(x['83-40000']-x['83-20000']))/2;dG=(x['79-40000']+x['83-40000'])/2-x['Gen13'];pair=(E['79-40000']-E['79-20000']+E['83-40000']-E['83-20000'])/2
rng=np.random.default_rng(413);delta=lambda t,n: np.mean(t[rng.integers(0,n,(4000,n))],axis=1);ci=lambda z:np.quantile(delta(z,len(z)),[.025,.975]).tolist()
def stats(mask):
 ii=np.flatnonzero(mask); n=len(ii); rr=ref[ii]; t=dT[ii]; s=dS[ii]; sg=dG[ii];
 return {'n':n,'means':{k:nz(v[ii]) for k,v in x.items()},'raw_mae':{k:nz(v[ii]) for k,v in E.items()},'clipped_mae':{k:nz(np.abs(cl(v[ii])-cl(rr))) for k,v in x.items()},'soft_mse':{k:nz((sig(v[ii])-sig(rr))**2) for k,v in x.items()},'teacher_mae_delta':nz(E['T40'][ii]-E['T20'][ii]),'student_mean_mae_delta':nz(pair[ii]),'student_ci95':ci(pair[ii]) if n>=10 else None,'teacher_delta_mean_abs':nz(np.abs(t)),'student_delta_mean_abs':nz(np.abs(s)),'sign_match_teacher_student_nonzero':nz(np.sign(s[(s!=0)&(t!=0)])==np.sign(t[(s!=0)&(t!=0)])) if np.any((s!=0)&(t!=0)) else None,'teacher_student_delta_corr_raw':cor(t,s),'teacher_student_delta_corr_clipped':cor(cl(x['T40'][ii])-cl(x['T20'][ii]),s),'student_shift_towards_ref_vs_gen13':nz((np.sign(rr-x['Gen13'][ii])*sg)>0),'teacher_rows_gain':int(np.sum((E['T40']-E['T20'])[ii]<0)),'student_rows_gain':int(np.sum(pair[ii]<0)),'T20_T40_same_clipped':int(np.sum(cl(x['T20'][ii])==cl(x['T40'][ii]))),'reference_beyond_clip':int(np.sum(np.abs(rr)>1000))}
groups={'all':np.ones(len(ref),bool)}
for j,k in enumerate(('phase','stm')):
 for v in sorted(set(t[j] for t in m)):groups[k+':'+v]=np.array([t[j]==v for t in m])
for lo,hi,name in [(2,12,'2-12'),(13,24,'13-24'),(25,32,'25-32')]:groups['material:'+name]=np.array([lo<=int(t[2])<=hi for t in m])
for lo,hi in [(0,100),(100,300),(300,1000),(1000,30000)]:groups[f'absref:{lo}-{hi}']= (np.abs(ref)>=lo)&(np.abs(ref)<hi)
for lo,hi in [(0,25),(25,100),(100,30000)]:groups[f'abslabeldiff:{lo}-{hi}']=(np.abs(dT)>=lo)&(np.abs(dT)<hi)
report={'scope':'e097 fixed 716 DEV ONLY, static integer inference from five immutable BNN, no engine searches, diagnostic not preregistered or independent Elo','pins':{k:sha(p) for k,p in files.items()},'bnns':{k:sha(p) for k,p in nets.items()},'groups':{k:stats(v) for k,v in groups.items() if v.any()},'diagnostics':{'student_40_minus_20_seed_corr':cor(x['79-40000']-x['79-20000'],x['83-40000']-x['83-20000']),'teacher_gain_contribution_by_margin':{k:float(np.sum((E['T40']-E['T20'])[v])) for k,v in groups.items() if k.startswith('absref:')},'student_gain_contribution_by_margin':{k:float(np.sum(pair[v]))for k,v in groups.items() if k.startswith('absref:')},'same_clipped_raw_changed':int(np.sum((dT!=0)&(cl(x['T20'])==cl(x['T40']))))}}
# validate actual archived gate numerically
actual=json.loads(files['gate'].read_text());assert abs(nz(E['79-40000']-E['79-20000'])-actual['contrasts']['matched20k']['seed_results'][0]['mae_delta'])<1e-10
out=pathlib.Path(__file__).parent/'REPORT.json';out.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n');print(out)
