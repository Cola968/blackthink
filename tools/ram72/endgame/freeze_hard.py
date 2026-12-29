"""Independent hard reference-win evaluation starts; no training selection."""
import argparse,collections,hashlib,json,sqlite3
from pathlib import Path
import chess
from diagnose import compose,oracle_open,oracle,NEW_OWNER,BUDGETS
from targeted import gate_read,GATE
from produce_night_selfplay import digest_hit
from verify_night_selfplay import orbit,sha,require,REC,board_from_key
HARD=[('KPK','P','',8,6),('KPP-K','PP','',6,7),('KRP-KR','RP','R',12,12),('KR-KP','R','P',10,10),('KBN-K','BN','',10,40),('KBB-K','BB','',8,25),('KQ-KR','Q','R',8,20)]
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--oracle',required=True);p.add_argument('--pilot',required=True);p.add_argument('--prior',required=True);p.add_argument('--out',required=True);a=p.parse_args();root=Path(a.root).resolve();tbdir=Path(a.oracle);_,_,dig=gate_read(root/'quarantine-gate.json');tb=oracle_open(tbdir);seen=set();prior=Path(a.prior);m=json.loads((prior/'frozen-suite.json').read_text());
 for x in m['starts']:seen.add(orbit(chess.Board(x['fen'])))
 for folder in ('depth','ablate'):
  rr=json.loads((prior/folder/'receipt.json').read_text());p0=prior/folder/'games.jsonl';require(sha(p0)==rr['ledger_sha'],'prior ledger bad')
  for l in p0.open():
   g=json.loads(l);bo=chess.Board(g['start']);seen.add(orbit(bo))
   for q in g['moves']:bo.push(bo.parse_uci(q['uci']));seen.add(orbit(bo))
 for f in (Path(a.pilot)/'verified').glob('*.btd'):
  with f.open('rb') as stream:
   for rec in iter(lambda:stream.read(REC.size),b''):
    o,bb,cp,wdl,stm,gid=REC.unpack(rec);seen.add(orbit(board_from_key(o.to_bytes(8,'little')+bb+bytes([stm]))))
 counts=collections.Counter();reject=collections.Counter();rows=[];db=sqlite3.connect('file:'+str(root/'night-dedup.sqlite')+'?mode=ro',uri=True,timeout=10)
 try:
  for ci,(name,w,b,target,threshold) in enumerate(HARD):
   for i in range(15000):
    if counts[name]>=target:break
    seed=202612399901000000+ci*20000+i;bo,at=compose(seed,w,b);k=orbit(bo)
    if k in seen or digest_hit(bo,dig) or db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone():reject['overlap']+=1;continue
    wdl,dtz=oracle(tb,bo,at)
    if wdl!=2 or dtz is None or dtz<threshold:reject['reference_stratum']+=1;continue
    seen.add(k);counts[name]+=1;rows.append({'name':name,'seed':seed,'id':f'HARD-{name}-{i:05d}','fen':bo.fen(),'attacker':at,'wdl_reference':wdl,'dtz_reference':dtz,'key_sha':hashlib.sha256(k).hexdigest()})
  require(len(rows)>=40,'insufficient hard reference wins')
 finally:db.close();tb.close()
 report={'scope':'EVAL_ONLY independent difficult reference wins; no train, join all final general; oracle selection only for benchmark','owner':NEW_OWNER,'gate':GATE,'oracle_sha':sha(tbdir/'receipt.json'),'budgets':list(BUDGETS),'defender':20000,'starts':rows,'counts':dict(counts),'rejected':dict(reject),'prior_manifest_sha':sha(prior/'frozen-suite.json'),'predeclared_thresholds':{name:{'target':n,'min_dtz':dtz} for name,_,_,n,dtz in HARD}};out=Path(a.out);require(not out.exists(),'already exists');out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='starts'}),flush=True)
if __name__=='__main__':main()
