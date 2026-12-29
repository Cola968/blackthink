"""Filter-only, known-scope canonical exact key extraction from supplied raw archive.
Never return/copy protected positions to training, display or logs. No global
coverage assertion. Every legal position in every supplied PGN + EPD included."""
import argparse,collections,hashlib,io,json,os,zipfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import chess,chess.pgn
from verify_night_selfplay import orbit,board_from_key,sha
def one(job):
 archive,name,dir=job; keys=set(); games=plies=0
 with zipfile.ZipFile(archive) as z:
  if name.endswith('.epd'):
   for line in z.read(name).decode().splitlines():
    b=chess.Board.from_epd(line)[0]; assert b.is_valid();keys.add(orbit(b));games+=1
  else:
   f=io.TextIOWrapper(z.open(name),encoding='utf-8-sig',errors='strict')
   while (g:=chess.pgn.read_game(f)) is not None:
    if g.errors: raise ValueError(f'PGN parse error {name}')
    b=g.board(); assert b.is_valid(); keys.add(orbit(b));games+=1
    for m in g.mainline_moves():
     if m not in b.legal_moves:raise ValueError(f'Illegal move {name}')
     b.push(m);plies+=1;keys.add(orbit(b))
   f.close()
 p=Path(dir)/(name.replace('/','_')+'.keys')
 with p.open('xb') as f:
  for k in sorted(keys):f.write(k)
 return dict(name=name,games_or_epd=games,plies=plies,distinct=len(keys),sha256=sha(p),path=p.name)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('archive');ap.add_argument('exact');ap.add_argument('out');ap.add_argument('--workers',type=int,default=3);a=ap.parse_args()
 out=Path(a.out);out.mkdir(exist_ok=False)
 with zipfile.ZipFile(a.archive) as z:names=[n for n in z.namelist() if n.endswith(('.pgn','.epd'))]
 assert len(names)==25
 with ProcessPoolExecutor(max_workers=a.workers) as e:
  results=[]
  for r in e.map(one,[(str(Path(a.archive).resolve()),n,str(out)) for n in names]):
   results.append(r);print(json.dumps(r),flush=True)
 Keys=set()
 for line in Path(a.exact).open():Keys.add(orbit(board_from_key(bytes.fromhex(line.strip()))))
 base=len(Keys)
 for r in results:
  p=out/r['path'];assert sha(p)==r['sha256']
  with p.open('rb') as f:
   while (k:=f.read(25)):
    assert len(k)==25;Keys.add(k)
 result=out/'known-exclusion-orbit.hex'
 with result.open('x') as f:
  for k in sorted(Keys):f.write(k.hex()+'\n')
 report=dict(scope="known exact protected feature orbits only; prior tiers A/B/C digest union separately mandatory; not complete",base_distinct_orbits=base,all_distinct_orbits=len(Keys),source_archive_sha256=sha(a.archive),base_sha256=sha(a.exact),exact_output_sha256=sha(result),sources=results)
 (out/'report.json').write_text(json.dumps(report,indent=2))
 print(json.dumps({k:v for k,v in report.items() if k!='sources'}),flush=True)
if __name__=='__main__':main()
