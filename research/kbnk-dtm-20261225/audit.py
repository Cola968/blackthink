from pathlib import Path
import csv, subprocess, json, statistics, chess, hashlib
p=Path('.').resolve();base=p.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';driver=p.parent/'improving-fallback-gen13/build/base_driver'
assert hashlib.sha256(base.read_bytes()).hexdigest()=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
rows=list(csv.DictReader(open('ORACLE.tsv'),delimiter='\t'));assert len(rows)==72 and len({r['fen'] for r in rows})==72
rec=[]
for i,r in enumerate(rows):
 b=chess.Board(r['fen']);assert b.is_valid() and not b.is_game_over()
 legal={x.uci() for x in b.legal_moves};ms={m:int(d) for m,d in (x.split(':') for x in r['moves'].split(','))}
 assert legal==set(ms)
 dtm=int(r['dtm']);assert dtm>0
 for n in (10000,100000,400000):
  out=subprocess.run([str(driver),str(base),str(n),'0','0',r['fen']],check=True,capture_output=True,text=True).stdout
  z=next(l for l in out.splitlines() if l.startswith('RESULT')).split('\t');nodes=int(z[1]);assert 0<nodes<=n and z[4] in legal and z[7]=='0'
  v=ms[z[4]];waste=None if v==-1 else (v-(dtm-1) if r['stm']=='0' else (dtm-1)-v)
  assert waste is None or waste>=0
  bcopy=b.copy();bcopy.push_uci(z[4]);assert not bcopy.is_checkmate() or v==0
  rec.append(dict(piece=r['piece'],stm=int(r['stm']),fen=r['fen'],dtm=dtm,budget=n,nodes=nodes,depth=int(z[2]),cp=int(z[3]),best=z[4],child_dtm=v,mate_delay=waste,draw_move=v==-1,pv=z[10:]))
  print(i+1,n,flush=True)
groups={}
for piece in ('BN',):
 for stm in (0,1):
  for budget in (10000,100000,400000):
   a=[r for r in rec if (r['piece'],r['stm'],r['budget'])==(piece,stm,budget)]
   delay=[r['mate_delay'] for r in a if r['mate_delay'] is not None]
   groups[f'{piece}-{stm}-{budget}']=dict(positions=len(a),optimal=sum(d==0 for d in delay),draw_moves=sum(r['draw_move'] for r in a),mean_delay=statistics.mean(delay),max_delay=max(delay),actual_nodes=sum(r['nodes'] for r in a),mate_reported=sum(abs(r['cp'])>=31872 for r in a))
Path('RAW.json').write_text(json.dumps(rec,indent=2)+'\n');Path('REPORT.json').write_text(json.dumps(dict(scope='exact self-generated 4-piece KBNK DTM oracle, theoretical technical fixtures not Elo or training; 50-move counter initially zero',groups=groups,positions=72,searches=216,oracle_sha256=hashlib.sha256(Path('ORACLE.tsv').read_bytes()).hexdigest()),indent=2)+'\n');print(groups)
