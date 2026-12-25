"""Read-only board-state loss audit; no labels generated, no training or release."""
import hashlib,json,pathlib,collections,concurrent.futures,os,time
import numpy as np
import chess
P=pathlib.Path(__file__).resolve().parent
S=P.parents[1]/'gen17-night'
M=S/'GEN17-NIGHT-CUMULATIVE-V60.json'; A=S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert sha(M)=='94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19'
assert sha(A)=='e6f62347d6c84d687ba1e6d471feb4846a7ce228acf3b4a678b163fbec5df4a4'
U=S/'day25-crosscloud/claude-0932/available-claude-union-v3.u64'; assert sha(U)=='c085afd52dbfb58f1ba96f4b5783eff97cf60dab8aa18d2786450b99044c0949'
CL=np.fromfile(U,'<u8')
H=S.parent/'kaggle-partial-holdout'
assert sha(H/'tierA-positions.u64')=='aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd'
assert sha(H/'tierB-positions.u64')=='0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8'
CL=np.union1d(CL,np.union1d(np.fromfile(H/'tierA-positions.u64','<u8'),np.fromfile(H/'tierB-positions.u64','<u8')))
st=S/'static-tech-fresh-20261225/full-path-keys.txt'; assert sha(st)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50'
STATIC=set(st.read_text().splitlines())
def rank(s):return ''.join('.'*int(c) if c.isdigit() else c for c in s)
def scan(job):
 name,expected,n=job; f=S/name/'retained.jsonl'; assert sha(f)==expected
 rows=[json.loads(l) for l in f.open()]; assert len(rows)==n
 keys=[r['network_symmetry_sha256'] for r in rows]
 x=np.fromiter((int.from_bytes(bytes.fromhex(t)[:8],'little') for t in keys),'<u8',n)
 j=np.searchsorted(CL,x); excl=(j<len(CL))&(CL[np.minimum(j,len(CL)-1)]==x)
 c=collections.Counter()
 for i,r in enumerate(rows):
  board,stm,rights,ep,half,full=r['fen'].split()
  ranks=board.split('/'); b=rank(ranks[0]);w=rank(ranks[-1])
  guessed=''.join(k for k,yes in [('K',w[4]=='K' and w[7]=='R'),('Q',w[4]=='K' and w[0]=='R'),('k',b[4]=='k' and b[7]=='r'),('q',b[4]=='k' and b[0]=='r')] if yes) or '-'
  assert set(rights.replace('-',''))<=set(guessed.replace('-',''))
  affected=rights!=guessed or ep!='-'; flags=['rows']
  if rights!=guessed:flags.append('guessed_castle_mismatch')
  if ep!='-':flags.append('ep_field_nonempty')
  if int(half)>=20:flags.append('halfmove_ge20')
  if int(half)>=50:flags.append('halfmove_ge50')
  if int(half)>=80:flags.append('halfmove_ge80')
  if int(half)>=99:flags.append('halfmove_ge99')
  if affected:
   true=chess.Board(r['fen']); recon=chess.Board(f'{board} {stm} {guessed} - 0 1')
   assert true.is_valid() and recon.is_valid()
   if true.has_legal_en_passant():flags.append('legal_ep_removed')
   tm={m.uci() for m in true.legal_moves}; rm={m.uci() for m in recon.legal_moves}
   if tm!=rm:flags.append('legal_move_set_changed')
   if tm-rm:flags.append('legal_moves_removed')
   if rm-tm:flags.append('illegal_moves_added')
   if r['bestmove'] not in rm:flags.append('original_teacher_move_missing')
  if r['teacher_cp_stm']* (r['outcome_stm']-.5)<0 and abs(r['teacher_cp_stm'])>=300:flags.append('abs300_cp_opposes_decisive_outcome')
  eligible=not (excl[i] or keys[i] in STATIC)
  groups=['ALL',r['phase'],r['split'],r['split']+'/'+r['phase'], 'REMAINING_BEFORE_OPEN_GATES' if eligible else 'KNOWN_EXCLUDED']
  for g in groups:
   for flag in flags:c[g+'/'+flag]+=1
 return {'shard':name,'sha256':expected,'counts':dict(c)}
if __name__=='__main__':
 a=json.loads(A.read_text());m=json.loads(M.read_text());jobs=[]
 for s in m['shards']:
  if s['name'] in a['shards']:
   z=a['shards'][s['name']]; assert z['rows_sha256']==s['retained_sha256']
   jobs.append((s['name'],z['rows_sha256'],s['counts']['retained']))
 assert len(jobs)==411 and sum(j[2] for j in jobs)==3549490
 out=P/'checkpoints.jsonl'; done={}
 if out.exists():
  for l in out.open():
   q=json.loads(l); done[q['shard']]=q
 assert all(q['sha256']==h for k,h,n in jobs if (q:=done.get(k)))
 with out.open('a') as f, concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
  for q in pool.map(scan,[j for j in jobs if j[0] not in done]):
   done[q['shard']]=q; f.write(json.dumps(q,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
   if len(done)%10==0:print('shards',len(done),'of',len(jobs),flush=True)
 total=collections.Counter()
 for q in done.values():total.update(q['counts'])
 assert len(done)==411 and total['ALL/rows']==3549490 and total['KNOWN_EXCLUDED/rows']==34217 and total['REMAINING_BEFORE_OPEN_GATES/rows']==3515273
 report={'job_id':'BT-D-001','training_authorized':False,'scope':'full realized40k rows, not Claude BTDATA1 corpus; exact board-rule state loss from guessed castling and dropped EP/halfmove; not measured history effects; known exclusions only','source_manifest_sha256':sha(M),'legal_audit_sha256':sha(A),'shards':len(done),'counts':dict(total),'checkpoints_sha256':sha(out)}
 (P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True));print('REPORT',sha(P/'REPORT.json'),json.dumps(report),flush=True)
