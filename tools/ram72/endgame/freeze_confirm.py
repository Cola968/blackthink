"""Frozen independent confirmation starts. New seed namespace, prior eval trajectories excluded."""
import argparse,collections,hashlib,json,sqlite3
from pathlib import Path
import chess
from diagnose import compose,oracle_open,oracle,NEW_OWNER
from targeted import gate_read,GATE
from produce_night_selfplay import digest_hit,prefix_moves
from verify_night_selfplay import orbit,sha,require,REC,board_from_key
CLASSES=[('KBN-K','BN','',20,40),('KBB-K','BB','',20,25),('KRP-KR','RP','R',12,12),('KR-KP','R','P',4,10),('KPK','P','',4,6)]
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--oracle',required=True);p.add_argument('--pilot',required=True);p.add_argument('--prior',required=True);p.add_argument('--out',required=True);p.add_argument('--broad-out',required=True);a=p.parse_args();root=Path(a.root).resolve();tbdir=Path(a.oracle);_,_,dig=gate_read(root/'quarantine-gate.json');tb=oracle_open(tbdir);seen=set();prior=Path(a.prior);source_receipts=[]
 for folder in ('depth','ablate','hard-depth','guide','hard-ablate'):
  rr=json.loads((prior/folder/'receipt.json').read_text());q=prior/folder/'games.jsonl';require(sha(q)==rr['ledger_sha'] and rr['status']=='EVAL_ONLY_COMPLETE_MATRIX','prior ledger incomplete');source_receipts.append(sha(prior/folder/'receipt.json'))
  for l in q.open():
   g=json.loads(l);bo=chess.Board(g['start']);seen.add(orbit(bo))
   for m in g['moves']:bo.push(bo.parse_uci(m['uci']));seen.add(orbit(bo))
 for f in (Path(a.pilot)/'verified').glob('*.btd'):
  with f.open('rb') as stream:
   for rec in iter(lambda:stream.read(REC.size),b''):
    o,bb,cp,wdl,stm,gid=REC.unpack(rec);seen.add(orbit(board_from_key(o.to_bytes(8,'little')+bb+bytes([stm]))))
 db=sqlite3.connect('file:'+str(root/'night-dedup.sqlite')+'?mode=ro',uri=True,timeout=10);cnt=collections.Counter();reject=collections.Counter();rows=[];broad=[]
 def excluded(b):
  k=orbit(b);return k in seen or digest_hit(b,dig) or db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone() is not None
 try:
  for ci,(name,w,b,target,threshold) in enumerate(CLASSES):
   for i in range(20000):
    if cnt[name]>=target:break
    seed=202612399904000000+ci*25000+i;bo,at=compose(seed,w,b);k=orbit(bo)
    if excluded(bo):reject['overlap']+=1;continue
    wd,dtz=oracle(tb,bo,at)
    if wd!=2 or dtz is None or dtz<threshold:reject['reference_stratum']+=1;continue
    seen.add(k);cnt[name]+=1;rows.append({'name':name,'seed':seed,'id':f'CONF-{name}-{i:05d}','fen':bo.fen(),'prefix':[],'attacker':at,'wdl_reference':wd,'dtz_reference':dtz,'key_sha':hashlib.sha256(k).hexdigest()})
  require(len(rows)==60,'confirmation quotas not met')
  # Separate broad paired regression: fresh actual own legal standard-start prefixes. No oracle selection.
  for i in range(10000):
   if len(broad)>=80:break
   seed=202612399905500000+i;op=prefix_moves(seed)
   if not op:continue
   b=chess.Board();bad=False
   for mv in op:
    b.push(b.parse_uci(mv))
    # Initial common prefixes are not used as test starts; screen final exact start and future path.
   # Keep broad starts materially balanced and not already terminal/check. No teacher or external score selection.
   vals={1:1,2:3,3:3,4:5,5:9,6:0};mat=[sum(vals[p.piece_type] for p in b.piece_map().values() if p.color==c) for c in (False,True)]
   if abs(mat[0]-mat[1])>1 or len(b.piece_map())<26 or b.is_check():reject['broad_material_filter']+=1;continue
   if excluded(b):reject['broad_overlap']+=1;continue
   seen.add(orbit(b));broad.append({'name':'BROAD','seed':seed,'id':f'BROAD-{i:05d}','fen':b.fen(),'prefix':op,'attacker':None,'wdl_reference':None,'dtz_reference':None,'key_sha':hashlib.sha256(orbit(b)).hexdigest()})
  require(len(broad)==80,'broad quotas not met')
 finally:db.close();tb.close()
 common={'scope':'EVAL_ONLY independent confirmation; all future general joins required; never train','owner':NEW_OWNER,'gate':GATE,'oracle_sha':sha(tbdir/'receipt.json'),'source_receipts':source_receipts,'rejections':dict(reject),'tc':'5+0.05'}
 for p,items,kind in [(Path(a.out),rows,'ENDGAME'),(Path(a.broad_out),broad,'BROAD')]:
  require(not p.exists(),'manifest exists');p.write_text(json.dumps({**common,'kind':kind,'starts':items,'counts':dict(collections.Counter(x['name'] for x in items))},indent=2,sort_keys=True)+'\n');print(kind,len(items),sha(p),flush=True)
if __name__=='__main__':main()
