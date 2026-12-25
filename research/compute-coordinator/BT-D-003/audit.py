"""Existing own quarantined endgames, read-only paired diagnostic. No training/no labels output."""
import pathlib,json,hashlib,collections,heapq,subprocess,concurrent.futures,statistics,numpy as np,chess
P=pathlib.Path(__file__).resolve().parent; R=P.parents[1]; S=R/'gen17-night'
N=R/'gen17-recovery/gen13-c0.bnn'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
M=S/'GEN17-NIGHT-CUMULATIVE-V60.json';A=S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json'
assert sha(M)=='94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19'
assert sha(A)=='e6f62347d6c84d687ba1e6d471feb4846a7ce228acf3b4a678b163fbec5df4a4'
assert sha(N)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
a=json.loads(A.read_text());m=json.loads(M.read_text());heaps=[[],[],[]];n=0;groups=collections.Counter()
# Smallest deterministic hashes per group; keep 2048 candidate rows to enforce global game disjoint selection.
for i,s in enumerate(m['shards']):
 if s['name'] not in a['shards']:continue
 f=S/s['name']/'retained.jsonl';assert sha(f)==s['retained_sha256']==a['shards'][s['name']]['rows_sha256']
 for l in f.open():
  r=json.loads(l);n+=1
  if r['phase']!='endgame':continue
  hm=int(r['fen'].split()[4]);g=0 if hm>=99 else 1 if hm>=80 else 2 if hm<10 else None
  if g is None:continue
  groups[g]+=1;key=int(hashlib.sha256(('BT-D-003-LOCKED:'+r['network_symmetry_sha256']).encode()).hexdigest(),16)
  h=heaps[g];t=(-key,s['name'],r['network_symmetry_sha256'],r)
  if len(h)<2048:heapq.heappush(h,t)
  elif t>h[0]:heapq.heapreplace(h,t)
 if i%50==0:print('SCAN',i,n,flush=True)
assert n==3549490
selected=[];seen=set()
for k,h in enumerate(heaps):
 group=[]
 for _,s,_,r in sorted(h,reverse=True):
  if r['game_id'] in seen:continue
  seen.add(r['game_id']);group.append((k,s,r))
  if len(group)==128:break
 assert len(group)==128;selected+=group
assert len(seen)==384
by=collections.defaultdict(list)
for i,(k,s,r) in enumerate(selected):by[s].append((i,k,r))
jobs={};meta={}
for s,rs in by.items():
 rows={int(r['game_id'].rsplit('-',1)[1]):(i,k,r) for i,k,r in rs}
 for l in (S/s/'games-complete.jsonl').open():
  g=json.loads(l)
  if g['seed'] not in rows:continue
  i,k,r=rows[g['seed']];moves=g['moves'][:r['ply']];b=chess.Board()
  for tok in moves:
   mv=chess.Move.from_uci(tok);assert mv in b.legal_moves;b.push(mv)
  assert b.fen(en_passant='legal')==r['fen']
  jobs[i]=f'{i} '+ ' '.join(moves)+'\n'
  meta[i]={'group':k,'canonical_sha256':r['network_symmetry_sha256'],'prior_move':r['bestmove'],'prior_score':r['teacher_cp_stm'],'prior_depth':r['depth'],'prior_nodes':r['actual_nodes'],'rep2':b.is_repetition(2),'rep3':b.is_repetition(3),'can_claim_threefold':b.can_claim_threefold_repetition(),'can_claim_fifty':b.can_claim_fifty_moves()}
assert len(jobs)==384
# Only local selection metadata not paths/FEN for evidence.
selected_sha=hashlib.sha256(''.join(meta[i]['canonical_sha256'] for i in range(len(meta))).encode()).hexdigest()
print('SELECT',len(meta),dict(groups),selected_sha,flush=True)
def work(k):
 x=subprocess.check_output([str(P/'history_ab'),str(N)],input=''.join(jobs[i] for i in range(384) if i%3==k),text=True)
 return [l.split('\t') for l in x.splitlines()]
with concurrent.futures.ThreadPoolExecutor(3) as ex:raw=sum(ex.map(work,range(3)),[])
d={}
for i,mode,n,depth,move,cp,legal in raw:d[(int(i),int(mode))]=dict(nodes=int(n),depth=int(depth),move=move,cp=int(cp),legal=bool(int(legal)))
assert len(d)==768
out={'job_id':'BT-D-003','source_manifest_sha256':sha(M),'legal_audit_sha256':sha(A),'net_sha256':sha(N),'driver_sha256':sha(P/'history_ab'),'driver_source_sha256':sha(P/'history_ab.cpp'),'rows':384,'selection_digest_order_sha256':selected_sha,'eligible_group_rows':dict(groups),'training_authorized':False,'scope':'selected quarantined own endgames, true FEN and actual path, same driver/profile, only history argument differs (no reconstituted castling/EP effect); not independent Elo or new training','groups':{}}
for k in range(3):
 ids=[i for i in meta if meta[i]['group']==k];c=collections.Counter();deltas=[]
 for i in ids:
  x=d[i,0];y=d[i,1];z=meta[i];c['rows']+=1
  for feature in ['rep2','rep3','can_claim_threefold','can_claim_fifty']:c[feature]+=z[feature]
  c['origin_history_exact_match']+=(y['cp'],y['move'],y['depth'],y['nodes'])==(z['prior_score'],z['prior_move'],z['prior_depth'],z['prior_nodes'])
  c['nohistory_legal']+=x['legal'];c['history_legal']+=y['legal']
  if x['nodes']!=40000 or y['nodes']!=40000 or not (x['legal'] and y['legal']) or max(abs(x['cp']),abs(y['cp']))>=10000:
   c['nonexact_or_mate_or_illegal']+=1;continue
  c['strict_pair']+=1;c['move_diff']+=x['move']!=y['move'];c['cp_sign_diff']+=x['cp']*y['cp']<0
  delta=abs(x['cp']-y['cp']);deltas.append(delta);c['abs_ge25']+=delta>=25;c['abs_ge100']+=delta>=100
 if deltas:
  v=np.asarray(deltas);rng=np.random.default_rng(20261225+k);boots=v[rng.integers(0,len(v),(10000,len(v)))].mean(axis=1)
  c['MAE_cp']=float(v.mean());c['median_cp']=float(np.median(v));c['max_cp']=int(v.max());c['mean_ci95']=np.quantile(boots,[.025,.975]).tolist()
 out['groups'][['halfmove_ge99','halfmove_80_98','halfmove_lt10'][k]]=dict(c)
out['actual_nodes_both_arms']=sum(v['nodes'] for v in d.values())
(P/'REPORT.json').write_text(json.dumps(out,indent=2,sort_keys=True));print('REPORT',sha(P/'REPORT.json'),json.dumps(out),flush=True)
