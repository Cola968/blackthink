import argparse,collections,hashlib,json,pathlib
import chess,numpy as np
from verify_night_selfplay import orbit,sha
D=pathlib.Path('blackthink-audit/ram72/endgame/root-depth-stability-20261230');N=D.parent.parent/'night';R=D/'run'
def hit(arr,key):
 d=int.from_bytes(hashlib.sha256(key).digest()[:8],'little');i=int(np.searchsorted(arr,np.uint64(d)));return i<len(arr)and int(arr[i])==d
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True,type=pathlib.Path);a=ap.parse_args();assert not a.out.exists()
 keys=set();stats=collections.Counter();errors=[];files={}
 def key(b):keys.add(orbit(b).hex())
 def replay(h):
  b=chess.Board();key(b)
  for u in h:b.push(b.parse_uci(u));key(b)
  return b
 for f in sorted(R.glob('*.jsonl')):
  files[f.name]=sha(f)
  for l in f.open():
   try:
    x=json.loads(l)
    if x['event']=='end':
     b=replay(x['history']);assert b.fen()==x['fen']and orbit(b).hex()==x['feature_orbit'];stats['source_ends']+=1
    if x['event']=='terminal':stats['ledger_nodes']+=x['nodes']
   except Exception as e:errors.append(str((f.name,repr(e))))
 for f in sorted(R.glob('*.raw')):
  files[f.name]=sha(f);b=None;budget=None;native=None;d1=None
  for l in f.open():
   try:
    if l.startswith('>> position startpos'):
     assert budget is None;b=replay(l.split()[4:] if ' moves 'in l else[])
    elif l.startswith('>> go nodes '):
     assert b is not None and budget is None;z=l.split();budget=int(z[3]);native=None;d1=None;stats['raw_queries']+=1
    elif l.startswith('info depth ')and ' pv 'in l:
     q=b.copy();z=l.split()
     if z[2]=='1' and 'seldepth'in z:d1=int(z[z.index('nodes')+1])
     for u in z[z.index('pv')+1:]:q.push(q.parse_uci(u));key(q)
    elif l.startswith('info string RDS move '):
     q=b.copy();q.push(q.parse_uci(l.split()[4]));key(q);stats['root_observed_moves']+=1
    elif l.startswith('info string ram72 nodes '):
     assert native is None and budget is not None;native=int(l.split()[4]);stats['raw_nodes']+=native
    elif l.startswith('bestmove '):
     assert budget is not None and native is not None and d1 is not None and 0<d1<=budget and d1<=native<=budget+1 and (d1<budget or native==budget)
     q=b.copy();q.push(q.parse_uci(l.split()[1]));key(q);stats['completed_queries']+=1;stats['plus_one']+=native==budget+1;budget=None
   except Exception as e:errors.append(str((f.name,l[:120],repr(e))))
  if budget is not None:errors.append(f.name+': unfinished raw query')
 # Runner keys must be exact subset of independently recovered positions.
 runner=set()
 for f in R.glob('*.hex'):runner.update(f.read_text().splitlines())
 if not runner<=keys:errors.append('runner keys not subset independent replay')
 uf=N/'g4-known-union-post-generated-smoke-20261230/known-all-digests.u64';op=N/'opus-tierDE-20261230/diagnosis-roots.u64';pool=N/'g4-own-g3-sensible-pool-20261230/final-pool/pool.jsonl'
 assert sha(uf)=='0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720' and sha(op)=='e6c5591664c25671a1433f4320698e716420e6b4761b3c4e0ef608aef06b7dab' and sha(pool)=='1c72874bbc7739988b8b37bb89f29cba2811472637aff95df95423060fcedfb9'
 u=np.memmap(uf,dtype='<u8',mode='r');o=np.memmap(op,dtype='<u8',mode='r');prod=set()
 for l in pool.open():
  b=chess.Board()
  for i,m in enumerate(json.loads(l)['prefix'],1):
   b.push_uci(m)
   if i>=12:prod.add(orbit(b))
 panel=R/'manifest.json'
 if panel.exists():
  files['manifest.json']=sha(panel);rows=json.loads(panel.read_text());assert len(rows)==48
  for r in rows:
   b=chess.Board();assert not hit(o,orbit(b))
   for i,m in enumerate(r['history'],1):
    b.push_uci(m);k=orbit(b);assert not hit(o,k)
    if i>=12:assert not hit(u,k)and k not in prod
   assert b.fen()==r['fen']and orbit(b).hex()==r['feature_orbit']
  assert len({r['feature_orbit']for r in rows})==48 and len({tuple(r['history'][:12])for r in rows})==48
  stats['panel_roots']=48
 a.out.mkdir();fp=a.out/'eval-only-orbits.hex';fp.write_text(''.join(sorted(k+'\n'for k in keys)))
 valid=not errors and stats['raw_nodes']==stats['ledger_nodes'] and stats['raw_queries']==stats['completed_queries'] and stats['raw_nodes']<=50000000
 result=dict(status='COMPLETE_CLEAN'if valid else'PARTIAL_OR_INVALID_SALVAGE_ONLY',stats=dict(stats),runner_keys=len(runner),all_eval_keys=len(keys),keys_sha=sha(fp),files=files,errors=errors[:30],error_count=len(errors),result_sha=sha(R/'result.json')if(R/'result.json').exists()else None)
 (a.out/'receipt.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True))
 assert valid
if __name__=='__main__':main()

