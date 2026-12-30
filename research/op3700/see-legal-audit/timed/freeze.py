import os,pathlib,json,sys,hashlib,collections
import chess,numpy as np
B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72')
O=B/'endgame/see-timed-frozen-20261230'
sys.path.insert(0,str(B/'night'));sys.path.insert(0,str(B/'endgame'))
import corr_evidence_screen as src
from verify_night_selfplay import orbit,sha,require
assert os.sched_getaffinity(0)=={7}
SEED=370020261234
N=200
oldmf=B/'endgame/corr-evidence-screen-20261230/frozen/manifest.json'
old=json.loads(oldmf.read_text())
# Exact inherited old pins; latest prospective union and UHO separately.
quality=B/'night/quality-final-20261230.json';require(sha(quality)==src.QUALITY,'quality')
dig=[(old['digest_pins'][1][0],pathlib.Path(old['digest_pins'][1][1])),('d7b4220ca1c39fa068647c2d83a96998c74e51c77729367943142c883eb7049d',B/'night/handover-g3/known-all-digests-claimsafe-v2-see-1317-20261230.u64')]
for h,p in dig:require(sha(p)==h,'digest SHA')
digs=[np.memmap(p,dtype='<u8',mode='r')for h,p in dig]
for d in digs:require(len(d)>0 and np.all(d[1:]>d[:-1]),'digest monotonic')
extras=[(h,pathlib.Path(p))for h,p in old['exclude_pins']]
known=set()
for h,p in extras:
 require(sha(p)==h,'exact key pin')
 for l in p.open():k=bytes.fromhex(l.strip());require(len(k)==25,'bad orbit');known.add(k)
gid_specs=[(h,pathlib.Path(p))for h,p in old['gid_exclusions']]
for p in [oldmf,B/'endgame/deep-midgame5-20261230/frozen/eval-only-source-game-ids.txt',B/'endgame/deep-root-instability-20261230/run/manifest.json',B/'endgame/claimsafe-generator/manifest.json']:
 gid_specs.append((sha(p),p))
excluded=set()
for h,p in gid_specs:
 require(sha(p)==h,'gid pin')
 if p.suffix=='.json':
  j=json.loads(p.read_text())
  if 'starts' in j:excluded.update(int(s['game_id'])for s in j['starts'] if 'game_id'in s)
  elif 'selected'in j:excluded.update(int(s['gid'])for s in j['selected'])
  elif 'seeds'in j:excluded.update(int(s['source_gid'])for s in j['seeds'])
  elif 'gid'in j:excluded.add(int(j['gid']))
  else:raise ValueError(p)
 else:excluded.update(int(l.strip())for l in p.open() if l.strip())
require(len(excluded)>=745,'prior GID exclusions insufficient: '+str(len(excluded)))
def is_known(k):
 if k in known:return True
 x=np.uint64(int.from_bytes(hashlib.sha256(k).digest()[:8],'little'))
 return any((lambda i:i<len(d)and d[i]==x)(int(np.searchsorted(d,x)))for d in digs)
root=B/'night/handover-g3';qs=json.loads(quality.read_text());require(qs['total_rows']==2744065,'bad inventory')
counts=collections.Counter();chosen=[];used=set();ids=set(excluded);allpaths=set();scanned=[]
for loc,h in sorted(qs['receipts'].items(),key=lambda z:src.stable(SEED,z[0])):
 p=(root/loc).resolve();require(p.is_relative_to(root)and sha(p)==h,'receipt pin')
 r=json.loads(p.read_text());require(r['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY','status')
 if p.parent.name=='scout-verified':continue
 for w in r['workers']:
  bdir=p.parent.parent/w['path'];rp=bdir/'receipt.json';require(sha(rp)==w['receipt_sha256'],'worker pin')
  wr=json.loads(rp.read_text());gp=bdir/'games.jsonl';require(sha(gp)==wr['ledger_sha256'],'ledger pin')
  for l in gp.open():
   g=json.loads(l);gid=g['game_id'];gb=g['budget']
   if gid in ids or gb not in (10000,20000)or counts[gb]>=100:continue
   b=chess.Board();hist=[];pathkeys={orbit(b)}
   for u in g['prefix']:b.push(b.parse_uci(u));hist.append(u);pathkeys.add(orbit(b))
   cands=[]
   for i,m in enumerate(g['search']):
    k=orbit(b);ply=len(hist);npm=sum(len(b.pieces(t,col))*v for t,v in ((2,3),(3,3),(4,5),(5,9)) for col in (True,False))
    if 16<=ply<=32 and not b.is_check() and npm>=24 and m.get('aligned') is True and m.get('completed_depth',0)>0 and m.get('cp') is not None and abs(m['cp'])<=150 and k not in used and not is_known(k) and b.outcome(claim_draw=False)is None:
     cands.append((src.stable(SEED,gid,i),dict(id=gid,game_id=gid,game_seed=g['seed'],source_budget=gb,history=hist.copy(),fen=b.fen(en_passant='fen'),feature_orbit=k.hex(),source_receipt=loc,source_receipt_sha256=h,worker_receipt_sha256=w['receipt_sha256'],source_ledger_sha256=wr['ledger_sha256'],source_search_ply=i,source_score=m['cp'],scope='EVAL_ONLY')))
    b.push(b.parse_uci(m['uci']));hist.append(m['uci']);pathkeys.add(orbit(b))
   require(b.outcome(claim_draw=False)is not None and b.outcome(claim_draw=False).result()==g['result'],'original natural result mismatch')
   if cands:
    _,s=min(cands,key=lambda z:z[0]);chosen.append(s);ids.add(gid);used.add(bytes.fromhex(s['feature_orbit']));counts[gb]+=1;allpaths.update(pathkeys)
   if len(chosen)==N:break
  if len(chosen)==N:break
 scanned.append(loc)
 if len(chosen)==N:break
require(counts=={10000:100,20000:100},'underfilled '+str(counts))
chosen.sort(key=lambda s:src.stable(SEED,'pair',s['id']))
m=dict(schema='SEE_TIMED_BROAD_V1',scope='EVAL_ONLY',pairs=N,seed=SEED,tc='5+0.05',max_plies=400,selection='template corr_evidence_screen.freeze; 16–32 ply, |source CP|<=150, npm>=24, aligned, 100/source budget, one GID and one distinct start feature orbit; no treatment or outcome selection',claim_policy='natural outcome only, no score adjudication or optional claim adjudication; strict clock flags separately; caps incomplete',quality_sha=src.QUALITY,prior_corr_manifest_sha=sha(oldmf),digest_pins=[[h,str(p)]for h,p in dig],exclude_pins=[[h,str(p)]for h,p in extras],gid_exclusions=[[h,str(p)]for h,p in gid_specs],excluded_gid_count=len(excluded),scanned_receipts=scanned,starts=chosen)
(O/'manifest.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n')
(O/'eval-only-source-game-ids.txt').write_text(''.join(str(s['game_id'])+'\n'for s in chosen))
(O/'eval-only-starts.hex').write_text(''.join(k.hex()+'\n'for k in sorted(used)))
(O/'eval-only-source-paths.hex').write_text(''.join(k.hex()+'\n'for k in sorted(allpaths)))
print(json.dumps(dict(pairs=len(chosen),counts=dict(counts),excluded_gid_count=len(excluded),pathkeys=len(allpaths),scanned=scanned,manifest_sha=sha(O/'manifest.json'))))
