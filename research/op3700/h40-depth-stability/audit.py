"""Independent raw UCI/source-history replay and EVAL-only salvage for H40 diagnostic."""
import collections,hashlib,json,pathlib,re,statistics,time
import chess,numpy as np
from verify_night_selfplay import orbit,sha
D=pathlib.Path('blackthink-audit/ram72/night/g4-h40-depth-stability-20261230');F=D/'freeze';R=D/'run';O=D/'audit'
B=(2500,5000,10000,20000,40000,200000);CAP=40000000;SEED=202612309950;REPS=10000
def ck(v,m):
 if not v:raise RuntimeError(m)
def jd(p):return json.loads(p.read_bytes())
def raw_queries(path):
 marker=None;lines=[]
 for l in path.open():
  l=l.rstrip('\n')
  if l.startswith('@@ query '):
   if marker is not None:yield marker,lines
   marker=tuple(map(int,l.split()[2:]));lines=[]
  elif marker is not None:
   if l=='>> quit':yield marker,lines;marker=None;lines=[]
   else:lines.append(l)
 if marker is not None:yield marker,lines
def bootstrap(vals,groups):
 rng=np.random.default_rng(SEED);a=np.array(vals,float);s=np.array(groups);parts=[a[(s==g)&np.isfinite(a)]for g in sorted(set(groups))]
 if any(len(x)==0 for x in parts):return None
 estimates=sum(x[rng.integers(0,len(x),(REPS,len(x)))].mean(axis=1)for x in parts)/len(parts)
 return dict(n=int(np.isfinite(a).sum()),stratum_n=[len(x)for x in parts],mean=float(sum(x.mean()for x in parts)/len(parts)),ci95=list(map(float,np.percentile(estimates,[2.5,97.5]))))
def main():
 ck(not O.exists(),'immutable audit');t=time.monotonic();rows=jd(F/'manifest.json');keys=set();rawtot=0;plus=0;raws=0;complete=0;errors=[];res=collections.defaultdict(dict);ledger_nodes=0;parity=0;files={}
 def key(b):keys.add(orbit(b).hex())
 def replay(moves):
  b=chess.Board();key(b)
  for u in moves:b.push(b.parse_uci(u));key(b)
  return b
 # Every selected original full trajectory is protected regardless of native result.
 for x in rows:
  b=replay(x['full_history']);ck(b.outcome(claim_draw=False)is not None and b.outcome(claim_draw=False).result()==x['original_result'],'full source replay')
 sourcekeys=set((F/'source-full-paths.hex').read_text().splitlines());ck(keys==sourcekeys,'frozen full-source path equality')
 for cpu in (4,5):
  p=R/f'worker-{cpu}.jsonl';q=R/f'worker-{cpu}.raw'
  if not p.exists()or not q.exists():errors.append(f'missing lane {cpu}');continue
  files[p.name]=sha(p);files[q.name]=sha(q);ledger={}
  for l in p.open():
   try:
    x=json.loads(l)
    if x['event']=='terminal':ledger_nodes+=x['nodes']
    else:ck((x['index'],x['budget'])not in ledger,'duplicate ledger');ledger[x['index'],x['budget']]=x
   except Exception as e:errors.append(str((p.name,repr(e))))
  for marker,lines in raw_queries(q):
   raws+=1
   try:
    i,gid,budget=marker;r=rows[i];ck(r['gid']==gid and budget in B and i%2==cpu-4,'marker source')
    b=replay(r['history']);ck(b.fen()==r['fen']and orbit(b).hex()==r['key'],'manifest root')
    ck(lines[:6]==['>> ucinewgame','>> setoption name Clear Hash','>> position startpos moves '+' '.join(r['history']),'>> d','>> eval','>> isready'],'reset/position/eval commands')
    fen=[l.removeprefix('info string fen ')for l in lines if l.startswith('info string fen ')];st=[re.fullmatch(r'info string eval (-?\d+) \(side to move, NNUE\)',l)for l in lines];st=[x for x in st if x]
    ck(len(fen)==1 and fen[0]in(b.fen(),b.fen(en_passant='fen'))and len(st)==1 and int(st[0].group(1))==r['static_cp'],'native static FEN')
    parsed=[];pvc=0
    for l in lines:
     if l.startswith('info depth ')and ' pv 'in l:
      z=l.split();v=b.copy();pv=z[z.index('pv')+1:]
      for u in pv:v.push(v.parse_uci(u));key(v)
      pvc+=1
      if 'seldepth'in z:parsed.append(dict(depth=int(z[2]),kind=z[z.index('score')+1],score=int(z[z.index('score')+2]),nodes=int(z[z.index('nodes')+1]),pv=pv))
    tele=[l for l in lines if l.startswith('info string ram72 nodes ')];ck(len(tele)==1,'native telemetry');f=dict(zip(tele[0].split()[3::2],tele[0].split()[4::2]));n=int(f['nodes']);rawtot+=n;ck(lines[-1].startswith('bestmove ') and lines.count('>> go nodes '+str(budget))==1,'go/bestmove')
    mv=b.parse_uci(lines[-1].split()[1]);v=b.copy();v.push(mv);key(v)
    d1=[z['nodes']for z in parsed if z['depth']==1];ck(len(d1)==1 and 0<d1[0]<=budget and d1[0]<=n<=budget+1 and (d1[0]<budget or n==budget),'node cap')
    plus+=n==budget+1;z=parsed[-1];aligned=f['completed']==f['played']and z['pv'][0]==mv.uci()
    ck(f['hidden']=='768' and f['played']==mv.uci() and int(f['depth'])==z['depth']and (z['kind']!='cp'or int(f['score'])==z['score']),'raw score/depth')
    x=ledger.pop((i,budget));ck(x['id']==r['id']and x['gid']==gid and x['nodes']==n and x['complete']==parsed and x['d1']==d1[0]and x['static_cp']==r['static_cp'] and x['score']==z['score'] and x['kind']==z['kind'] and x['depth']==z['depth']and x['played']==mv.uci() and x['completed']==f['completed']and x['reported_score']==int(f['score']) and x['aligned']==aligned and x['pv_count']==pvc,'raw ledger exact')
    if budget==40000:
     ck(n==40000 and aligned and z['kind']=='cp'and (z['score'],z['depth'],mv.uci(),pvc)==(r['new_cp'],r['h40_depth'],r['h40_bestmove'],r['h40_pv_count']),'40k parity');parity+=1
    res[i][budget]=x;complete+=1
   except Exception as e:errors.append(str((q.name,marker,repr(e))))
  if ledger:errors.append(f'{p.name} {len(ledger)} unpaired ledger rows')
 runnerkeys=set()
 for p in R.glob('*.hex'):runnerkeys.update(p.read_text().splitlines())
 if not runnerkeys<=keys:errors.append('runner keys not contained')
 term=R/'terminal.json';result=R/'result.json'
 if term.exists():
  tr=jd(term);ck(tr['codes']==[0,0]and tr['failure']is None,'terminal code')
  for name,h in tr['files'].items():ck(sha(R/name)==h,'terminal hash '+name)
 else:errors.append('no terminal')
 valid=not errors and len(res)==128 and all(set(x)==set(B)for x in res.values())and rawtot==ledger_nodes and rawtot<=CAP and raws==complete==768 and parity==128 and result.exists()
 primary=None;fresh=None
 if valid:
  groups=[f'{r["role"]}|{r["budget"]}'for r in rows];delta=[];freshdelta=[]
  def good(q):return q['aligned']and q['valid_budget']and q['kind']=='cp'
  for i,r in enumerate(rows):
   q=res[i][200000];old=r['old_cp'];new=r['new_cp'];ref=q['score']
   delta.append(abs(old-ref)-abs(new-ref)if good(q)else float('nan'))
   f=res[i][r['budget']];freshdelta.append(abs(f['score']-ref)-abs(new-ref)if good(q)and good(f)else float('nan'))
  primary=bootstrap(delta,groups);fresh=bootstrap(freshdelta,groups)
  z=jd(result)
  ck(z['actual_native_nodes']==rawtot and z['h40_exact_40k_parity']==128,'run totals')
  for a,b in [(primary,z['primary_old_minus_h40_abs_error']),(fresh,z['paired_fresh_same_ori_budget_minus40k_abs_error'])]:
   ck(a['n']==b['n']and a['stratum_n']==b['stratum_n']and np.allclose([a['mean'],*a['ci95']],[b['mean'],*b['ci95']],rtol=0,atol=1e-10),'independent paired bootstrap')
 O.mkdir();fp=O/'eval-only-orbits.hex';fp.write_text(''.join(sorted(x+'\n'for x in keys)))
 out=dict(status='COMPLETE_CLEAN_EVAL_ONLY'if valid else'PARTIAL_INVALID_SALVAGE_ONLY',queries_raw=raws,queries_verified=complete,raw_nodes=rawtot,ledger_nodes=ledger_nodes,conditional_plus_one=plus,h40_exact_40k_parity=parity,source_full_keys=len(sourcekeys),runner_eval_keys=len(runnerkeys),all_eval_keys=len(keys),keys_sha=sha(fp),source_gid_sha=sha(F/'eval-only-source-gids.txt'),manifest_sha=sha(F/'manifest.json'),result_sha=sha(result)if result.exists()else None,terminal_sha=sha(term)if term.exists()else None,primary_bootstrap=primary,fresh_bootstrap=fresh,raw_files=files,error_count=len(errors),errors=errors[:30],wall_seconds=time.monotonic()-t)
 (O/'receipt.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps(out,sort_keys=True),flush=True);ck(valid,'audit incomplete')
if __name__=='__main__':main()

