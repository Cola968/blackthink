"""Fresh own G3 EVAL-only source adapter. Default dry-run; verified root grant required.
No production, training, local-PC use or old DB writes. A launch is one bounded source.
"""
import argparse, pathlib, os, time, json, shutil, fcntl, hashlib, collections
import chess
import source_gate_v2 as s
import depth127
import teacherxl_runner as r
import teacherxl_checkpoint_contract as c
import verify_night_selfplay as v

STATUS='ROOT_AUTHORIZED_FRESH_G3_EVAL_SOURCE_V2_ONLY'
EXE_SHA='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa'
NET_SHA='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
POLICY='FRESH_STARTPOS_2x2000_RESTRICTED_FIRST12_THEN_5000_AUTO_TERMINAL_MAX_DEPTH127_PROVEN_SOURCE_ONLY_V2'
def need(ok,msg):c.need(ok,msg)
def size(d):return sum(x.stat().st_size for x in d.rglob('*') if x.is_file())
def load(path,h):
 need(c.sha(path)==h,'manifest/grant SHA mismatch');return c.jread(path)
def bind(x):
 p=pathlib.Path(x['path']).resolve();need(p.is_file() and c.sha(p)==x['sha256'],'unverified pinned file '+str(p));return p
def load_ids(p):
 ids=[int(x) for x in p.read_text().splitlines()];need(len(ids)==len(set(ids)) and all(0<=x<2**32 for x in ids),'invalid GID inventory');return set(ids)
def preflight(m):
 need(m['status']=='PINNED_KNOWN_SCOPE_FRESH_SOURCE_NO_TRAINING' and m['policy']==POLICY,'manifest scope')
 need(m['complete_known_scope'] is True and m['prior_gid_inventory_reviewed_by_root'] is True and m['external_namespace_coordinated'] is True,'missing prior source inventory/namespace clearance')
 for k,module_path in [('controller',__file__),('source_gate',s.__file__),('depth127_helper',depth127.__file__),('runner',r.__file__),('checkpoint',c.__file__),('orbit_codec',v.__file__)]:
  need(bind(m['code'][k])==pathlib.Path(module_path).resolve(),'code identity mismatch '+k)
 exe,net=bind(m['engine']),bind(m['net'])
 need(m['engine']['sha256']==EXE_SHA and m['net']['sha256']==NET_SHA,'wrong real G3 executable/net')
 ack=bind(m['source_v2_ack']);need(any(x['sha256']==m['source_v2_ack']['sha256'] for x in m['source_receipts']),'V2 authorization receipt missing')
 o=c.jread(ack);need(o['author']=='Cola968' and o['id']==8252288305 and 'Depth-127 searches that end before 5k nodes: accepted at the source stage' in o['body'] and 'Unaligned groups: rejected' in o['body'],'V2 authorization mismatch')
 src=pathlib.Path(m['depth127_source_dir']).resolve();need(depth127.check_pins(src,exe,net),'MAX_DEPTH127 engine/source/net pins mismatch')

 u,db,h40,gids,forbidden=[bind(m[k]) for k in ('known_union','original_db','h40_orbits','held_gids','prior_gid_inventory')]
 need(m['held_gids']['sha256']==s.GID_SHA,'held GID pin')
 need(len(m['source_receipts'])>0 and len(m['supplemental_indexes'])>0,'missing receipt/supplemental inventory')
 for p in m['source_receipts']:bind(p)
 for p in m['supplemental_indexes']:bind(p)
 prior=load_ids(forbidden);need(load_ids(gids)<=prior,'held GID absent from prior inventory')
 mem=s.Membership(u,db,h40,[(bind(p),p['sha256'],p['kind']) for p in m['supplemental_indexes']])
 need(all(gid in prior for (gid,) in mem.db.execute('select gid from games')),'original DB generated GIDs absent from prior inventory')
 need((m['max_seconds']<=600 and 0<m['max_seconds']) and 8*1024**2<=m['max_bytes']<=64*1024**2,'bounded pilot caps')
 need(0<len(m['attempts'])<=3,'pilot attempt bound')
 need(type(m['cpu']) is int and m['cpu']>=0,'CPU pin')
 need(os.sched_getaffinity(0)=={m['cpu']},'CPU affinity differs from isolated lease')
 reserved=set();seeds=set()
 for i,a in enumerate(m['attempts']):
  need(a['index']==i and a['seed']==s.seed_for(m['run_id'],i) and a['seed'] not in seeds,'invalid seed plan')
  seeds.add(a['seed']);need((a['phase']=='mid' and 32<=a['target_ply']<=70) or (a['phase']=='end' and 70<=a['target_ply']<=140),'phase/root target')
  need(tuple(a['reserved_gids'])==s.reserve(a['gid'],prior,reserved),'reservation mismatch')
 return exe,net,mem,prior,reserved

class SourceEngine(r.Engine):
 def restricted_query(self,b,allowed,budget):
  # Reuse exact native telemetry, legal PV, process group and raw journaling from audited runner.
  self.send('ucinewgame');self.send('isready');self.until('readyok',30)
  hist=[m.uci() for m in b.move_stack];pos='position startpos'+(' moves '+' '.join(hist) if hist else '')
  self.allowed=allowed
  try:q=super().query(b,pos,budget,1)
  finally:self.allowed=None
  return q
 def send(self,line):
  allowed=getattr(self,'allowed',None)
  if allowed and line.startswith('go nodes '):line+=' searchmoves '+' '.join(allowed)
  super().send(line)

def board_from_position(line):
 need(line=='position startpos' or line.startswith('position startpos moves '),'not full source history')
 b=chess.Board()
 for move in line.split()[3:]:
  need(b.outcome(claim_draw=False) is None,'position after terminal');b.push(b.parse_uci(move))
 return b

def query_from_raw(b,allowed,budget,lines):
 """Independent parse of one complete native search, not runner summary."""
 need(lines and lines[-1].startswith('bestmove '),'incomplete native query')
 native=[r.NATIVE.fullmatch(x) for x in lines if x.startswith('info string ram72')]
 need(len(native)==1 and native[0],'ambiguous native receipt')
 n,score,d,completed,played,h=native[0].groups();n,d,score,h=map(int,(n,d,score,h))
 best=lines[-1].split()[1];need(h==768 and played==best and b.parse_uci(best) in b.legal_moves and (not allowed or best in allowed),'illegal/unattributed move')
 infos=[x for line in lines if (x:=r.parse_info(line)) is not None]
 paths=[]
 for x in infos:
  z=b.copy(stack=True)
  need(not allowed or x['pv'][0] in allowed,'PV outside restricted group')
  for u in x['pv']:
   need(z.outcome(claim_draw=False) is None,'PV after terminal');z.push(z.parse_uci(u))
  paths.append(x['pv'])
 comp=[x for x in infos if x['completed'] and x['depth']==d and x['mpv']==1 and x['bound']=='exact']
 need(comp and comp[-1]['pv'][0]==completed and comp[-1]['nodes']<=n,'no proven completed CP')
 top=comp[-1];need((top['score_type']=='cp' and top['score']==score) or (top['score_type']=='mate' and abs(score)>29000),'native CP/mate mismatch')
 short_cap=not allowed and budget==5000 and depth127.raw_proven(lines,infos,top,n,best,completed,budget)
 need(0<n<=budget+1 and (n>=budget or b.legal_moves.count()==1 or top['score_type']=='mate' or short_cap),'unexplained native short/overbudget query')
 return dict(uci=best,nodes=n,cp=top['score'] if top['score_type']=='cp' else None,mate=top['score'] if top['score_type']=='mate' else None,score_kind=top['score_type'],aligned=best==completed,depth=d,pv_paths=paths,early_stop='MAX_DEPTH_127' if short_cap else None)

def read_raw(raw,strict):
 """Read exact UCI search records and legally replay EVERY observed PV including incomplete query.
 Never silently drop malformed complete lines. Return all known played/query/PV orbit keys,
 raw complete query sequence, and partial flag. This is diagnostic only after failed engine."""
 queries=[];holds=set();b=None;go=None;outs=[];partial=False
 if not raw.exists():return queries,holds,True
 for line in raw.open('rb'):
  try:x=json.loads(line)
  except Exception:
   # fsync logger may die mid-line; preserve raw bytes but only parse fully observed records.
   if strict or line.endswith(b'\n'):raise
   partial=True;break
  z=x['line']
  if x['direction']=='in':
   if z.startswith('position '):
    need(go is None,'new position before bestmove')
    b=board_from_position(z);p=chess.Board();holds.add(s.orbit(p))
    for u in b.move_stack:p.push(u);holds.add(s.orbit(p))
   elif z.startswith('go nodes '):
    need(b is not None and go is None,'unbound native query')
    t=z.split();budget=int(t[2]);allowed=t[4:] if len(t)>3 and t[3]=='searchmoves' else []
    need(len(t)==3 or t[3]=='searchmoves','unexpected go mode');go=(budget,allowed);outs=[]
  elif x['direction']=='out' and go is not None:
   i=r.parse_info(z)
   if i:
    p=b.copy(stack=True);holds.add(s.orbit(p))
    for u in i['pv']:
     need(p.outcome(claim_draw=False) is None,'observed PV after terminal');p.push(p.parse_uci(u));holds.add(s.orbit(p))
   outs.append(z)
   if z.startswith('bestmove '):
    try:
     # A legal observed bestmove is held even if telemetry later fails.
     p=b.copy(stack=True);p.push(p.parse_uci(z.split()[1]));holds.add(s.orbit(p))
     q=query_from_raw(b,go[1],go[0],outs)
     queries.append((tuple(m.uci() for m in b.move_stack),go[1],go[0],q))
    except BaseException:
     if strict:raise
     partial=True
    go=None;outs=[]
  else:need(x['direction'] in ('in','out'),'unknown raw direction')
 if go is not None:partial=True
 need(not(strict and partial),'incomplete raw query')
 return queries,holds,partial

def verify_attempt(a,plan,hit,prior_paths):
 need(c.jread(a/'START.json')['attempt']==plan,'source start mismatch')
 e=a/'engine';i=c.jread(e/'SPAWN-IDENTITY.json');exit=c.jread(e/'EXIT.json')
 need(i['boot_id']==pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip() and r.group_absent(i['pgid']),'old executor/process-group absence not proven')
 need(exit['exit']==0 and exit['group_empty'] is True,'unverified engine exit')
 for name,k in [('uci.jsonl','uci_sha'),('observed-paths.jsonl','paths_sha'),('stderr.log','stderr_sha')]:need(c.sha(e/name)==exit[k],'native artifact mismatch')
 raw,keys,partial=read_raw(e/'uci.jsonl',True);iterq=iter(raw)
 logged=[json.loads(line) for line in (a/'source.jsonl').open('rb')];events=[];paths=set(prior_paths)
 # Deadline/budget stop status is not a chess result; replay exact stop point from journal.
 stop_counter=[0];stop_event=logged[-1];deadline_stop=stop_event.get('reason')=='DEADLINE_OR_STORAGE'
 def stop():
  stop_counter[0]+=1
  # Each stop decision only accepts a cutoff if every previously observed source event matched.
  return deadline_stop and len(events)==len(logged)-1
 def query(b,allowed,budget):
  p,g,n,q=next(iterq);need(p==tuple(m.uci() for m in b.move_stack) and g==allowed and n==budget,'independent query sequence mismatch');return q
 def journal(x):
  need(len(events)<len(logged) and x==logged[len(events)],'independent source event mismatch');events.append(x)
 out=s.generate_source(plan,query,hit,journal,stop,paths)
 need(len(events)==len(logged) and next(iterq,None) is None,'unmatched query/events')
 if out['root'] is not None:
  c.root_check(out['root'],hit,lambda k:k in prior_paths,set(),set(),set())
  # source candidate was created before outcome and full played game ends automatically.
  b,_=c.replay_prefix(out['full_moves']);need(b.outcome(claim_draw=False) and b.outcome(claim_draw=False).result()==out['source_result'],'natural source result mismatch')
 return out,keys|(paths-prior_paths)

def run_attempt(d,manifest_sha,plan,exe,net,hit,prior_paths,seconds,max_bytes,grant_sha):
 """One already-reserved source attempt. The caller validates plan/inventory and exact grant."""
 a=d/f"source-{plan['index']:03d}";need(not a.exists(),'existing source attempt: hold, never replay')
 need(c.storage_gate(shutil.disk_usage(d).free,1,max_bytes+8*1024**2),'source+hold storage gate')
 a.mkdir();c.fsync_dir(d);c.immutable(a/'START.json',dict(status=STATUS,manifest_sha=manifest_sha,grant_sha=grant_sha,attempt=plan,controller=r.proc_identity(os.getpid())))
 deadline=time.monotonic()+seconds;eng=None;paths=set(prior_paths)
 def stop():return time.monotonic()>=deadline-15 or size(a)>=max_bytes-4*1024**2 or shutil.disk_usage(a).free<c.HARD_RESERVE+72*1024**2
 try:
  with (a/'source.jsonl').open('xb') as j:
   eng=SourceEngine(exe,net,a/'engine',16,deadline,max_bytes-4*1024**2,False)
   def query(b,g,n):
    # Return independently parsed native transcript, including every observed PV.
    start=eng.raw.tell();q=eng.restricted_query(b,g,n)
    with (a/'engine'/'uci.jsonl').open('rb') as f:
     f.seek(start);lines=[json.loads(x) for x in f]
    outs=[];seen=False
    for x in lines:
     if x['direction']=='in' and x['line'].startswith('go nodes '):seen=True
     elif seen and x['direction']=='out':outs.append(x['line'])
    z=query_from_raw(b,g,n,outs);need(z['uci']==q['bestmove'] and z['nodes']==q['nodes'] and z['cp']==q['cp'],'native parser crosscheck')
    return z
   result=s.generate_source(plan,query,hit,lambda x:r.append(j,x),stop,paths)
   eng.close()
  out,keys=verify_attempt(a,plan,hit,prior_paths);need(out==result,'independent result mismatch')
  keys|=paths-prior_paths
  c.immutable(a/'HOLD.json',dict(status='ALL_OBSERVED_EVAL_ONLY',gids=plan['reserved_gids'],orbits=sorted(x.hex() for x in keys)))
  proof=dict(status='INDEPENDENT_FRESH_SOURCE_COMPLETE_EVAL_ONLY' if result['root'] else 'INDEPENDENT_FRESH_SOURCE_REJECT_EVAL_ONLY',manifest_sha=manifest_sha,attempt=plan,source_result=result,source_ledger_sha=c.sha(a/'source.jsonl'),exit_sha=c.sha(a/'engine'/'EXIT.json'),hold_sha=c.sha(a/'HOLD.json'),observed_keys=len(keys),source_bytes=size(a))
  c.immutable(a/'COMPLETE.json',proof);return proof
 except BaseException as ex:
  if eng is not None:eng.abort()
  # Durable raw logs are authoritative for observed PVs even on interruption.
  # If replay fails, preserve raw files; never create a complete receipt.
  diagnostic=None
  try:
   _,k,_=read_raw(a/'engine'/'uci.jsonl',False);paths|=k
  except BaseException as secondary:diagnostic=f'{type(secondary).__name__}: {secondary}'
  c.immutable(a/'ABORT-HOLD.json',dict(status='BLOCK_ALL_RESERVED_EVAL_ONLY',manifest_sha=manifest_sha,attempt=plan,error=f'{type(ex).__name__}: {ex}',raw_parse_error=diagnostic,gids=plan['reserved_gids'],observed_orbits=sorted(x.hex() for x in paths-prior_paths)))
  raise

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--manifest',type=pathlib.Path,required=True);ap.add_argument('--manifest-sha',required=True);ap.add_argument('--out',type=pathlib.Path,required=True);ap.add_argument('--attempt',type=int,default=0);ap.add_argument('--launch',action='store_true');ap.add_argument('--grant',type=pathlib.Path);ap.add_argument('--grant-sha');a=ap.parse_args()
 m=load(a.manifest,a.manifest_sha);exe,net,mem,prior,reserved=preflight(m)
 try:
  need(0<=a.attempt<len(m['attempts']),'invalid attempt index')
  plan=m['attempts'][a.attempt]
  if not a.launch:
   print(json.dumps(dict(status='DRY_RUN_NO_ENGINE',attempt=plan,reserved=len(reserved),prior_gid_count=len(prior),free_bytes=shutil.disk_usage(a.out.parent).free,manifest_sha=a.manifest_sha)));return
  need(a.grant is not None and a.grant_sha,'separate root grant required')
  g=load(a.grant,a.grant_sha)
  need(g==dict(status=STATUS,policy=POLICY,manifest_sha=a.manifest_sha,attempt_index=a.attempt,max_seconds=m['max_seconds'],max_bytes=m['max_bytes'],cpu=m['cpu'],output=str(a.out.resolve())),'grant scope mismatch')
  a.out.mkdir(exist_ok=True);c.fsync_dir(a.out.parent)
  with (a.out/'controller.lock').open('ab') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   p=a.out/'RESERVATIONS.json';v=dict(status=STATUS,manifest_sha=a.manifest_sha,gids=sorted(reserved),attempts=m['attempts'])
   if not p.exists():c.immutable(p,v)
   else:need(c.jread(p)==v,'reservation mismatch')
   holds=set()
   # Sequential only. Every older attempt must have exact independent receipt and positively absent process.
   # Never restart ambiguous or partial source. Entire reserved block remains hold.
   previous=sorted(a.out.glob('source-*'))
   need(len(previous)==a.attempt,'nonsequential/previous source already exists')
   for i,old in enumerate(previous):
    need(old.name==f'source-{i:03d}' and (old/'COMPLETE.json').is_file(),'prior incomplete source blocks restart')
    rc=c.jread(old/'COMPLETE.json');need(rc['manifest_sha']==a.manifest_sha and c.sha(old/'HOLD.json')==rc['hold_sha'] and c.sha(old/'source.jsonl')==rc['source_ledger_sha'],'old source receipt/checksum mismatch')
    out,keys=verify_attempt(old,m['attempts'][i],mem.hit,holds);need(out==rc['source_result'],'old source independent replay')
    h=c.jread(old/'HOLD.json');need(h['gids']==m['attempts'][i]['reserved_gids'] and set(h['orbits'])=={x.hex() for x in keys},'old hold inventory mismatch');holds|=keys
   proof=run_attempt(a.out,a.manifest_sha,plan,exe,net,mem.hit,holds,m['max_seconds'],m['max_bytes'],a.grant_sha)
   print(json.dumps(proof))
 finally:mem.close()
if __name__=='__main__':main()
