"""Read-only historical GEN17 archive sample audit; no label rewrites or training.
Requires claim_core.py from OP3700 original audit, python-chess, an exact source archive + pinned SHA.
"""
import argparse, collections, hashlib, json, pathlib, re, zipfile
import chess
from claim_core import new_state,advance,automatic_from_history,claim_flags,crosscheck

def sha(b): return hashlib.sha256(b).hexdigest()
POLICIES={
 '26468ebd72806bef511b35eebfe187b2a63e7bbcce2b11b58aef8e81076c37e9':'LEGACY_PROSPECTIVE_CLAIM_TRUE',
 'e61860cec26144c7f137fcf3dc0cf0db58cd29387b63917d14a9f6b0b889c59f':'LEGACY_PROSPECTIVE_CLAIM_TRUE',
 '12893bf49602b3c8256d8da3c3ca30812ff3f84da80d7da811323a94e487f391':'REACHED_THRESHOLD_FORCED_CLAIM',
 '10813273c32f9be445e5f51335dd53d29cc4cf93ea911b9be3a4cd8ff57cac20':'REACHED_THRESHOLD_FORCED_CLAIM',
 '855423b9985fcd6588460f7453be6320c4acea792a7f7b8cf18e9ef732afc9f4':'REACHED_THRESHOLD_FORCED_CLAIM',
}
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('archive',type=pathlib.Path);ap.add_argument('--sha256',required=True)
 ap.add_argument('--limit',type=int,default=80,help='fixed deterministic sample of terminal games, not a population estimate')
 ap.add_argument('--seed',type=int,default=20261230)
 a=ap.parse_args();assert 1<=a.limit<=300
 raw=a.archive.read_bytes();assert sha(raw)==a.sha256
 assert len(raw)<8*1024*1024,'small archive only'
 with zipfile.ZipFile(a.archive) as z:
  assert z.testzip() is None
  members=[x for x in z.namelist() if not x.endswith('/')]
  names={pathlib.PurePosixPath(x).name:x for x in members};assert len(names)==len(members)
  assert len([n for n in names if n=='REPORT.json'])==1
  report=json.loads(z.read(names['REPORT.json']))
  policy=POLICIES.get(report['producer_sha256']);assert policy,'unknown source producer/policy: do not infer'
  assert report['training_authorized'] is False
  for n,h in report['files'].items(): assert n in names and sha(z.read(names[n]))==h,(n,'member SHA')
  def rows(n):return [json.loads(x) for x in z.read(names[n]).splitlines()]
  rawgames={};worker_names=sorted(n for n in names if re.fullmatch(r'worker\d+\.jsonl',n))
  assert len(worker_names)==report['workers']
  for n in worker_names:
   for g in rows(n):
    assert set(g)=={'engine','index','moves','over','samples','stats'}
    assert g['index'] not in rawgames;rawgames[g['index']]=g
  complete=rows('games-complete.jsonl');assert len(complete)==report['valid_complete_games']
  assert len(rawgames)==report['games_attempted'] and len(complete)==len({g['seed'] for g in complete})
  for g in complete:
   q=rawgames[g['seed']];assert g['moves']==q['moves'] and g['termination']==q['over']
   assert g['result'] in ('1-0','0-1','1/2-1/2') and q['over'] not in ('opening_rejected','ply-limit')
  # Rows for selected complete games only; archive entire retained inventory still checked against report.
  retained=rows('retained.jsonl');excluded=rows('excluded.jsonl')
  assert len(retained)==report['eligible_local_candidates']
  assert len(retained)==len({(r['game_id'],r['ply']) for r in retained})
  assert not ({(r['game_id'],r['ply']) for r in retained}&{(r['game_id'],r['ply']) for r in excluded})
  chosen=sorted(complete,key=lambda x:sha((str(a.seed)+':'+str(x['seed'])).encode()))[:a.limit]
  ids={f"GEN17-SELF-NNUE-{x['seed']}" for x in chosen}
  by=collections.defaultdict(dict)
  for r in retained:
   if r['game_id'] in ids:by[r['game_id']][r['ply']]=r
  counts=collections.Counter()
  for g in chosen:
   b,rep,dup=new_state();first_loser=None;first_any=None;first_current=None
   winner=None if g['result']=='1/2-1/2' else (g['result']=='1-0')
   gid=f"GEN17-SELF-NNUE-{g['seed']}";hit=0
   rows=by[gid];q=rawgames[g['seed']];samples={x['ply']:x for x in q['samples']};assert len(samples)==len(q['samples'])
   for ply,uci in enumerate(g['moves']):
    m=b.parse_uci(uci);assert m in b.legal_moves
    assert automatic_from_history(b,rep,True) is None,'move after automatic terminal'
    flags=claim_flags(b,rep,dup,True)
    if flags or (g['seed']+ply)%2048==0:crosscheck(b,flags)
    if flags:
     counts['claim_opportunity_plies']+=1
     if first_any is None:first_any=ply
     if any(k.endswith('_CURRENT') for k in flags) and first_current is None:first_current=ply
     if winner is not None and b.turn!=winner and first_loser is None:first_loser=ply
    if ply in rows:
     r=rows[ply];ss=samples[ply]
     assert chess.Board(r['fen']).fen(en_passant='legal')==b.fen(en_passant='legal')
     assert r['teacher_cp_stm']==ss['cp'] and r['bestmove']==ss['bestmove'] and r['actual_nodes']==ss['actual_nodes']
     assert b.parse_uci(r['bestmove']) in b.legal_moves
     assert r['game_result_white']==g['result'] and r['outcome_stm']==(0.5 if winner is None else float(winner==b.turn))
     hit+=1
    rep,dup=advance(b,m,rep,dup)
   assert hit==len(rows)
   auto=b.outcome(claim_draw=False)
   if auto:counts['automatic_final']+=1;res=auto.result()
   elif policy=='REACHED_THRESHOLD_FORCED_CLAIM':
    assert b.is_repetition(3) or b.is_fifty_moves()
    counts['reached_forced_final']+=1;res='1/2-1/2'
   else:
    o=b.outcome(claim_draw=True);assert o is not None
    counts['legacy_claim_terminal_final']+=1;res=o.result()
   assert res==g['result']
   counts['audited_games']+=1;counts['legal_plies']+=len(g['moves']);counts['retained_rows_linked']+=hit
   counts['decisive_games']+=winner is not None
   counts['games_with_any_claim_before_played_end']+=first_any is not None
   counts['games_with_reached_claim_before_played_end']+=first_current is not None
   counts['decisive_games_with_loser_claim_before_played_end']+=first_loser is not None
   if first_loser is not None:
    counts['rows_before_loser_claim']+=sum(ply<first_loser for ply in rows)
    counts['rows_at_or_after_loser_claim']+=sum(ply>=first_loser for ply in rows)
  print(json.dumps({'status':'SELECTED_ARCHIVE_POLICY_AUDIT_ONLY','archive':a.archive.name,'archive_sha256':a.sha256,'producer_sha256':report['producer_sha256'],'engine_source_sha256':report['engine_source_sha256'],'policy':policy,'original_complete_games':len(complete),'original_retained_rows':len(retained),'selected_seed_sha256':sha(json.dumps([g['seed'] for g in chosen],separators=(',',':')).encode()),'sample':dict(counts),'limitations':'single frozen archive sample, nonrepresentative; claims optional under chess rules, no automatic label corrections, old-biased WDL invalid designation unchanged, no training or clear handoff'},indent=2))
if __name__=='__main__':main()
