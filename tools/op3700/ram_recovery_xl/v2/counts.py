"""Read-only, ledger-pinned move inventory; no generation/labels. Retained rows exact draft payload + final exclusions."""
import pathlib,json,hashlib,collections,struct,time,sys,resource,os
import numpy as np,chess
B=pathlib.Path(__file__).resolve().parent.parent; D=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(B)); from verify_night_selfplay import packed,orbit,REC
def sha(p): return hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
def js(p): return json.loads(p.read_bytes())
def req(ok,msg):
 if not ok: raise ValueError(msg)
def atom(p,d):
 tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(d,sort_keys=True)+'\n');os.replace(tmp,p)
P=B/'g4-wdl-provenance-audit-20261231.json';req(sha(P)=='80ff0f01536b4fae3eca6b131e5c7860cb790fa196640d0e5656f93836ba2146','source manifest');p=js(P)
U=B/'g4-final-interrupted-delivery-known-20261231/known-all-digests.u64';req(sha(U)=='678e1fe93b6359184d1430ec1bd9bfc61ec57285d0baee45c7fc29229c8ad01c','union pin');union=np.memmap(U,dtype='<u8',mode='r');req(len(union)==30402930,'union count')
H=B/'g4-mid-interrupted-prefix-evidence-20261231/final-combined-held-gids.txt';req(sha(H)=='75869b50a5d15669b6457c7f932bfd42b465daa4ee20bad9bffc9476391d72e6','held pin');held=set(map(int,H.read_text().split()));req(len(held)==4237,'held count')
def array(x):
 f=pathlib.Path(x['path']);req(f.stat().st_size==32*x['rows'] and sha(f)==x['sha'],'row file pin '+str(f));return np.memmap(f,mode='r',dtype=np.uint8).reshape(-1,32)
target=set()
for f in p['files']:
 if f['scope'] in ('V1_original','V2_original','M_original'):
  a=array(f);target.update(map(int,np.unique(a[:,28:].copy().view('<u4'))))
req(len(target)==128452,'target mismatch')
# Exact original draft rows, plus final M rows; final scope excludes current known union/held.
f=[x for x in p['files'] if x['scope'] in ('V1_draft_original','V2_draft_original','M_final')]
d=np.concatenate([array(x) for x in f]); gids=d[:,28:].copy().view('<u4').ravel();ix=np.argsort(gids,kind='stable');d=d[ix];gids=gids[ix];del ix
def canonical(raw):
 occ=raw[:,:8]; pn=raw[:,8:24]; side=raw[:,24]
 mask=np.unpackbits(occ,axis=1,bitorder='little').astype(bool);n=mask.sum(axis=1)
 pieces=np.empty((len(raw),32),dtype=np.uint8);pieces[:,::2]=pn&15;pieces[:,1::2]=pn>>4
 valid=np.arange(32)[None,:]<n[:,None]
 expanded=np.full((len(raw),64),255,dtype=np.uint8);expanded[mask]=pieces[valid]
 grid=expanded.reshape(-1,8,8);out=raw.copy()
 for z,swap in [(grid[:,:,::-1],False),(grid[:,::-1,:],True),(grid[:,::-1,::-1],True)]:
  flat=z.reshape(-1,64);ispiece=flat!=255;compact=np.zeros((len(raw),32),dtype=np.uint8);v=flat[ispiece]
  if swap:v=np.where(v<6,v+6,v-6).astype(np.uint8)
  compact[valid]=v
  v=np.concatenate([np.packbits(ispiece,axis=1,bitorder='little'),compact[:,::2]+(compact[:,1::2]<<4),(side^int(swap))[:,None]],axis=1)
  diff=v!=out;first=np.argmax(diff,axis=1);less=np.any(diff,axis=1)&(v[np.arange(len(v)),first]<out[np.arange(len(v)),first]);out[less]=v[less]
 return out
def overlaps(raw):
 v=canonical(np.frombuffer(b''.join(raw),dtype=np.uint8).reshape(-1,25));x=np.fromiter((int.from_bytes(hashlib.sha256(r).digest()[:8],'little') for r in v),dtype='<u8',count=len(v));j=np.searchsorted(union,x);return (j<len(union))&(union[np.minimum(j,len(union)-1)]==x)
# validate vectorized canonical against original codec on random legal boards, incl EP and promo (feature excludes rights).
b=chess.Board(); raw=[]; expected=[]
import random
rng=random.Random(497)
for i in range(100):
 raw.append(packed(b)); expected.append(orbit(b))
 if b.is_game_over():b=chess.Board()
 else:b.push(rng.choice(list(b.legal_moves)))
req(canonical(np.frombuffer(b''.join(raw),dtype=np.uint8).reshape(-1,25)).tobytes()==b''.join(expected),'orbit parity')
print('INIT',len(target),len(d),flush=True)
def countgame(g):
 gid=g['game_id']; budget=g['budget'];b=chess.Board(); history=g['prefix'];moves=g['search'];c=collections.Counter();k=collections.Counter();raw=[];meta=[];claims=set();reps=collections.Counter();rep_sides=set();seen_claim=False
 lo,hi=np.searchsorted(gids,[gid,gid],side='left')[0],np.searchsorted(gids,[gid,gid],side='right')[1]; delivered=set(x.tobytes() for x in d[lo:hi]);req(len(delivered)==hi-lo,'duplicate exact delivered row')
 win={'1-0':2,'1/2-1/2':1,'0-1':0}[g['result']]
 for i,u in enumerate(history+[x['uci'] for x in moves]):
  key=b._transposition_key();reps[key]+=1
  if reps[key]>=2:rep_sides.add(b.turn)
  req(reps[key]<5 and b.halfmove_clock<150 and not b.is_insufficient_material(),'move after automatic draw')
  # Can-claim exact python-chess only if cheap prerequisites permit.
  claim=False
  if reps[key]>=3:claim=True
  if not claim and (not b.turn) in rep_sides:claim=b.can_claim_threefold_repetition()
  if not claim and b.halfmove_clock>=99:claim=b.can_claim_fifty_moves()
  if claim:claims.add(i);seen_claim=True
  m=b.parse_uci(u)
  if i>=len(history):
   q=moves[i-len(history)]; cp=q['cp']; n=q['nodes']; aligned=q['aligned'];depth=q['completed_depth'];sel=q['sel'];protect=q['protected_rejected'];sharp=b.is_check() or b.is_capture(m) or m.promotion is not None
   req(type(aligned) is bool and type(sel) is bool and type(protect) is bool and not (sel and protect),'flag schema')
   req(type(n) is int and 0<n<=budget+max(64,budget//100) and type(depth) is int and depth>=0,'telemetry bounds')
   # Ledger-completed matching move evidence, full budget conservative; no per-query native raw UCI.
   proven=aligned and depth>0 and n>=budget and cp is not None
   req(not sel or (proven and not sharp and abs(cp)<4000 and b.halfmove_clock<80),'selected semantics')
   k0=packed(b); raw.append(k0)
   row=REC.pack(int.from_bytes(k0[:8],'little'),k0[8:24],cp,win if b.turn else 2-win,int(not b.turn),gid) if sel else None
   meta.append((proven,sharp,sel,protect,aligned,row,depth,cp,n))
  # Repetition rights never recover after irreversible move. python-chess exact test.
  if b.is_irreversible(m):reps.clear();rep_sides.clear()
  b.push(m)
 o=b.outcome(claim_draw=False);req(o is not None and o.result()==g['result'],'nonterminal/result mismatch')
 if 'termination' in g: req(g['termination']==o.termination.name and b.fen()==g['final_fen'],'terminal trace')
 if 'claims' in g: req(claims=={x['ply'] for x in g['claims']},('claim event mismatch',gid,claims,{x['ply']for x in g['claims']}))
 c['games']=1;c['terminal_'+o.termination.name]=1;c['games_possible_claim']=int(seen_claim);c['claim_plies']=len(claims)
 excluded=overlaps(raw);req(len(excluded)==len(meta),'search count')
 retained=set();matched=set()
 for ex,(pr,sharp,sel,protect,aligned,row,depth,cp,n) in zip(excluded,meta):
  ok=not ex and gid not in held and not protect
  attrs={'searched':1,'ledger_aligned_completed_full_cp':int(pr),'played_unproven_conservative':int(not pr),'sharp':int(sharp),'sharp_ledger_proven':int(sharp and pr),'selected':int(sel),'protected_rejected_old':int(protect),'misaligned':int(not aligned),'aligned_completed_any':int(aligned and depth>0),'aligned_completed_short':int(aligned and depth>0 and n<budget),'aligned_completed_no_cp':int(aligned and depth>0 and cp is None),'aligned_completed_max_depth':int(aligned and depth==127)}
  c.update(attrs)
  if ok:k.update(attrs)
  if row in delivered:
   matched.add(row)
   if ok:retained.add(row)
 req(matched==delivered,('draft row without matching exact searched selected row',gid,len(matched),len(delivered)))
 c['draft_exact_rows']=len(delivered);c['retained_exact_rows']=len(retained);c['whole_gid_held']=int(gid in held);c['retained_games']=int(bool(retained));c['retained_games_possible_claim']=int(bool(retained) and seen_claim)
 c['retained_terminal_'+o.termination.name]=int(bool(retained));c['unheld_games']=int(gid not in held);c['unheld_games_possible_claim']=int(gid not in held and seen_claim);c['unheld_terminal_'+o.termination.name]=int(gid not in held);c['retained_rows_unproven']=0 # all retained row bytes matched only selected conservative condition
 c['retained_rows_sharp']=0 # all selected are quiet by verified predicate
 c['excluded_searched']=c['searched']-k['searched']
 for x,v in k.items():c['unheld_unprotected_'+x]=v
 return c
t=time.monotonic(); total=collections.defaultdict(collections.Counter); seen=set()
mode=sys.argv[1] if len(sys.argv)>1 else 'full';pins=p['source_ledger_pins']
if mode=='pilot':
 indices=[0,next(i for i,x in enumerate(pins)if x['wave']==181),next(i for i,x in enumerate(pins)if x['wave']==206)]
else:indices=range(len(pins))
out=D/('pilot' if mode=='pilot' else 'full');out.mkdir(exist_ok=True)
for i in indices:
 x=pins[i];f=pathlib.Path(x['path']);phase='V1'if x['wave']<=180 else 'V2'if x['wave']<=205 else 'M';cp=out/f'{i:04d}.json'
 if cp.is_file():r=js(cp);req(r['ledger_sha']==x['sha'] and r['script_sha']==sha(pathlib.Path(__file__)),'checkpoint pin')
 else:
  h=hashlib.sha256();c=collections.Counter();gs=[];n=0;t0=time.monotonic()
  for raw in f.open('rb'):
   h.update(raw);g=json.loads(raw);gid=g['game_id'];n+=1
   if gid not in target:continue
   c.update(countgame(g));gs.append(gid)
  req(h.hexdigest()==x['sha'] and n==x['records'],'ledger pin/count')
  r=dict(ledger_sha=x['sha'],script_sha=sha(pathlib.Path(__file__)),index=i,lineage=phase,wave=x['wave'],gids=gs,counts=c,wall_seconds=time.monotonic()-t0);atom(cp,r)
 req(not(set(r['gids'])&seen)and len(set(r['gids']))==len(r['gids']),'duplicate GID')
 seen.update(r['gids']);total[phase].update(r['counts'])
 print('LEDGER',i,phase,len(seen),round(time.monotonic()-t,2),json.dumps(r['counts'],sort_keys=True),flush=True)
 if i%10==0:atom(out/'progress.json',dict(gids=len(seen),counts=total,elapsed=time.monotonic()-t))
if mode=='full':req(seen==target,'missing source GIDs')
atom(out/'summary.json',dict(mode=mode,gids=len(seen),counts=total,elapsed=time.monotonic()-t,limitation='ledger aligned/full budget CP evidence only; no individual raw native UCI available; no BMV files/training release'))
print('DONE',json.dumps(total,sort_keys=True),flush=True)
