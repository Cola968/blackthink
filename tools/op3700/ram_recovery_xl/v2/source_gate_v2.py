"""Fresh EVAL-only root source generator core. No subprocesses; authenticated runner supplies
native own G3 query + durable raw/pv journaling and successful exit proof.
"""
import chess, hashlib, random, json, sqlite3, pathlib, os, numpy as np
from verify_night_selfplay import orbit,phase,sha
UNION_SHA='678e1fe93b6359184d1430ec1bd9bfc61ec57285d0baee45c7fc29229c8ad01c'
DB_SHA='6aa7dd28bc8819af77dbe56ae72b2904371f265bb2ccd4af6a121d700510b63d'
H40_SHA='071a4dabfd5868aa20487084525ef681ad0fee255213cf97392db6aa2fed408f'
GID_SHA='75869b50a5d15669b6457c7f932bfd42b465daa4ee20bad9bffc9476391d72e6'
def require(x,msg):
 if not x: raise ValueError(msg)
def seed_for(run_id,index):
 return int.from_bytes(hashlib.sha256(f'TeacherXL-fresh:{run_id}:{index}'.encode()).digest()[:8],'little')
def reserve(gid,prior,reserved):
 ids=tuple(range(gid,gid+17))
 require(all(0<=i<2**32 and i>>28!=0xc for i in ids),'forbidden GID namespace/bounds')
 require(not (set(ids)&(set(prior)|reserved)),'GID overlap')
 reserved.update(ids);return ids
def digest(k):return np.uint64(int.from_bytes(hashlib.sha256(k).digest()[:8],'little'))
class Membership:
 """Conservative all-original exact DB + exact H40 key file + all supplemental
 exact-orbit/digest indexes + current holdout. Supplemental completeness must
 be checked by the root and bound to launch manifest, not inferred here."""
 def __init__(self,union,db,h40,supplements):
  for f,s in ((union,UNION_SHA),(db,DB_SHA),(h40,H40_SHA)):
   require(sha(pathlib.Path(f))==s,'input SHA mismatch')
  self.uni=np.memmap(union,dtype='<u8',mode='r')
  require(len(self.uni)==30402930 and np.all(self.uni[1:]>self.uni[:-1]),'bad union')
  self.db=sqlite3.connect(pathlib.Path(db).resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
  self.keys={};self.digests=[]
  for p,s,kind in [(h40,H40_SHA,'orbit25')]+list(supplements):
   p=pathlib.Path(p); require(sha(p)==s,'bad supplemental SHA')
   if kind=='orbit25':
    require(p.stat().st_size%25==0,'bad key size')
    raw=p.read_bytes();self.keys[str(p)]={raw[i:i+25] for i in range(0,len(raw),25)}
   elif kind=='u64':
    a=np.memmap(p,dtype='<u8',mode='r');require(len(a)>0 and np.all(a[1:]>a[:-1]),'bad supplemental digest');self.digests.append(a)
   else:raise ValueError('unknown supplemental kind')
 def hit(self,k):
  d=digest(k)
  for a in [self.uni]+self.digests:
   i=np.searchsorted(a,d)
   if i<len(a) and a[i]==d:return True
  if any(k in s for s in self.keys.values()):return True
  return bool(self.db.execute('select 1 from seen where k=?',(k,)).fetchone())
 def close(self):self.db.close()
def strata(b):
 # Determined at source query/root reservation BEFORE the source's outcome.
 men=len(b.piece_map())
 require(2<=men<=32,'nonstandard material count')
 def passed():
  for col in (chess.WHITE,chess.BLACK):
   foes=list(b.pieces(chess.PAWN,not col))
   for sq in b.pieces(chess.PAWN,col):
    f,r=chess.square_file(sq),chess.square_rank(sq)
    if not any(abs(chess.square_file(t)-f)<=1 and (chess.square_rank(t)>r if col else chess.square_rank(t)<r) for t in foes):return True
  return False
 return dict(men=men,men_group='32-24' if men>=24 else ('23-14' if men>=14 else '<=13'),stm='w' if b.turn else 'b',passed_pawn=passed(),capture_or_check_available=any(b.is_capture(m) or b.gives_check(m) for m in b.legal_moves))

def eligible(board,q,desired,ply,target):
 return ply>=target and phase(board)==desired and not board.is_check() and not board.outcome(claim_draw=False) and q.get('aligned') is True and q.get('score_kind','cp')=='cp' and type(q.get('cp')) is int and abs(q['cp'])<=600
def generate_source(plan,query,hit,journal,stop,reserved_paths):
 """query(board, allowed_moves, requested_nodes)-> dict containing aligned,
 cp, nodes, uci, optional all actual pv paths; runner MUST durably record native
 transcript/attribution. journal(event)-> fsync. stop()->bool. No process calls.
 Returns a complete root only upon automatic terminal. All events (even rejects)
 retained, reserved_paths absorbs observed legal played/path/PV orbit keys.
 """
 gid=plan['gid'];seed=plan['seed'];desired=plan['phase'];target=plan['target_ply']
 require(desired in ('mid','end') and target>=12,'bad phase/target')
 b=chess.Board();hist=[];root=None;candidate_seen=False;reason=None
 rng=random.Random(seed);prior_paths=set(reserved_paths)
 def emit(event,**values):journal(dict(event=event,gid=gid,**values))
 emit('START',plan=plan)
 while True:
  k=orbit(b);prior_reserved=k in prior_paths
  reserved_paths.add(k)
  protected=len(hist)>=12 and (hit(k) or prior_reserved)
  if protected and root is None:
   reason='PROTECTED_PREFIX';break
  if protected:emit('POST_ROOT_OVERLAP',ply=len(hist),orbit=k.hex())
  result=b.outcome(claim_draw=False)
  if result is not None:
   reason='NATURAL_TERMINAL';break
  if stop():reason='DEADLINE_OR_STORAGE';break
  # Only early openings use variation. Candidate searches and later moves run unrestricted.
  choices=sorted(m.uci() for m in b.legal_moves)
  groups=[]
  if len(hist)<12 and len(choices)>1:
   rng.shuffle(choices);groups=[sorted(choices[::2]),sorted(choices[1::2])]
  else:groups=[[]]
  qs=[]
  for group in groups:
   if stop():reason='DEADLINE_OR_STORAGE';break
   budget=2000 if group else 5000
   q=query(b.copy(stack=True),group,budget)
   # Validate and hold all actual raw output paths; unknown engine internals not assumed.
   require(type(q.get('nodes')) is int and 0<q['nodes']<=budget+1,'invalid node budget')
   m=b.parse_uci(q['uci']);require(not group or m.uci() in group,'invalid restricted move')
   for path in q.get('pv_paths',[]):
    t=b.copy(stack=True)
    for u in path:
     require(t.outcome(claim_draw=False) is None,'PV after terminal')
     t.push(t.parse_uci(u));reserved_paths.add(orbit(t))
   emit('QUERY',ply=len(hist),allowed=group,budget=budget,response=q)
   qs.append(q)
  if reason:break
  if len(groups)>1:
   if any(q.get('aligned') is not True for q in qs):reason='UNALIGNED_OPENING_SCORE';break
   if any(type(q.get('cp')) is not int or q.get('score_kind','cp')!='cp' for q in qs):reason='NON_CP_OPENING';break
   best=max(q['cp'] for q in qs)
   if abs(best)>600:reason='OPENING_IMBALANCE';break
   options=[q for q in qs if q['cp']>=best-45 and abs(q['cp'])<=600]
   q=rng.choice(options)
  else:q=qs[0]
  if root is None and eligible(b,q,desired,len(hist),target):
   root=dict(gid=gid,seed=seed,phase=desired,ply=len(hist),prefix=list(hist),fen=b.fen(),feature_orbit=k.hex(),own_root_cp=q['cp'],source_query=q,strata=strata(b))
   emit('ROOT_RESERVED',root=root)
  m=b.parse_uci(q['uci'])
  b.push(m);hist.append(m.uci());emit('MOVE',ply=len(hist),uci=m.uci())
 end=dict(reason=reason,full_moves=hist,source_result=None if reason!='NATURAL_TERMINAL' else b.outcome(claim_draw=False).result(),root=root if reason=='NATURAL_TERMINAL' else None)
 emit('END',**end)
 return end
