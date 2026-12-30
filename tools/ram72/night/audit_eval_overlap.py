"""Known EVAL_ONLY trajectory exclusion snapshot, no write to production DB or data.
This cannot certify missing historical holdouts or training eligibility.
"""
import argparse,collections,hashlib,json,pathlib,sqlite3
import chess
from verify_night_selfplay import orbit,sha,require

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--eval-root',required=True);p.add_argument('--out',required=True);a=p.parse_args();r=pathlib.Path(a.root).resolve();e=pathlib.Path(a.eval_root).resolve();out=pathlib.Path(a.out);out.mkdir(exist_ok=False)
 manifests=['diagnostic/frozen-suite.json','diagnostic/hard-suite.json','confirm/endgame-suite.json','confirm/broad-suite.json'];starts={};sources={}
 for n in manifests:
  f=e/n;m=json.loads(f.read_text());sources[n]=sha(f)
  for s in m['starts']:
   require(s['id'] not in starts,'duplicate start');starts[s['id']]=s
 ledgers=['diagnostic/depth/games.jsonl','diagnostic/ablate/games.jsonl','diagnostic/hard-depth/games.jsonl','diagnostic/hard-ablate/games.jsonl','diagnostic/guide/games.jsonl','confirm/base-fixed/games.jsonl','confirm/guide-fixed/games.jsonl','confirm/timed-endgame-recovery/games.jsonl','confirm/timed-broad-final/games.jsonl'];expected=[215,172,310,248,36,80,80,120,160];by={};keys=set();allgames=0
 for n,count in zip(ledgers,expected):
  f=e/n;sources[n]=sha(f);k=set();gcount=0
  for l in f.open():
   g=json.loads(l);require(g['scope']=='EVAL_ONLY','unexpected scope');s=starts[g.get('start_id',g.get('id'))];require(s['fen']==g['start'],'start mismatch');prefix=s.get('prefix',[])
   if prefix:
    b=chess.Board();k.add(orbit(b))
    for x in prefix:b.push(b.parse_uci(x));k.add(orbit(b))
    require(b.fen()==s['fen'],'prefix mismatch')
   else:b=chess.Board(g['start']);k.add(orbit(b))
   for q in g['moves']:
    mv=b.parse_uci(q['uci']);require(mv in b.legal_moves,'illegal');b.push(mv);k.add(orbit(b))
   gcount+=1
  require(gcount==count,'count mismatch');by[n]={'games':gcount,'unique_orbits':len(k)};keys.update(k);allgames+=gcount
 keyfile=out/'eval-only-orbits.hex';keyfile.write_text(''.join(k.hex()+'\n' for k in sorted(keys)))
 with sqlite3.connect(f'file:{r}/night-dedup.sqlite?mode=ro',uri=True,timeout=10) as db:
  db.execute('BEGIN');snapshot_rows=db.execute('SELECT COUNT(*) FROM seen').fetchone()[0];snapshot_games=db.execute('SELECT COUNT(*) FROM games').fetchone()[0];hits=[k for k in sorted(keys) if db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone()]
 hitfile=out/'overlap-quarantine-exclude.hex';hitfile.write_text(''.join(k.hex()+'\n' for k in hits))
 report={'status':'PARTIAL_KNOWN_EVAL_SCOPE_CROSS_JOIN_ONLY','scope':'EVAL_ONLY known diagnostic trajectories and all raw moves incl broad prefixes and terminals; no training clearance, no production mutation','sources_SHA256':sources,'ledgers':by,'games':allgames,'unique_eval_orbits':len(keys),'eval_orbit_sha256':sha(keyfile),'snapshot_quarantine_rows':snapshot_rows,'snapshot_terminal_games':snapshot_games,'overlap_exact_orbits':len(hits),'overlap_sha256':sha(hitfile),'note':'Must rerun after final production and all missing historical holdouts provided; do not train or handoff current quarantine.'};(out/'receipt.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
