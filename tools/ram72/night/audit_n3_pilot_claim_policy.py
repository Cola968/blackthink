"""Read-only audit for exact original N3 100-game pilot archive. No outcome changes."""
import argparse,base64,collections,hashlib,io,json,pathlib,tarfile,random
import chess
EXPECTED='d7acaf9a34d4af8570f2c2e89204f98c020125541e1c37c206d62113bc5b39cf'
def main():
 ap=argparse.ArgumentParser();ap.add_argument('base64_archive',type=pathlib.Path);a=ap.parse_args()
 raw=base64.b64decode(b''.join(a.base64_archive.read_bytes().split()),validate=True)
 assert hashlib.sha256(raw).hexdigest()==EXPECTED
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
  members=[m for m in t.getmembers() if m.isfile()]
  configs=[m for m in members if pathlib.PurePosixPath(m.name).name=='config.json']
  assert len(configs)==1
  config=json.load(t.extractfile(configs[0]))
  cfg_hash=hashlib.sha256((json.dumps(config,sort_keys=True,separators=(',',':'),ensure_ascii=True)+'\n').encode()).hexdigest()
  gm=[m for m in members if pathlib.PurePosixPath(m.name).parent.name=='games' and m.name.endswith('.json')];assert len(gm)==100
  ids=set();c=collections.Counter()
  for m in gm:
   g=json.load(t.extractfile(m));assert g['index'] not in ids;ids.add(g['index'])
   assert g['engine_name'].lower().startswith('blackthink')
   assert g['config_sha256']==cfg_hash
   assert len(g['moves'])<=config['max_plies']
   samples={s['ply']:s for s in g['samples']};assert list(samples)==list(range(config['random_plies'],len(g['moves']),config['sample_every']))
   b=chess.Board()
   rng=random.Random(int(hashlib.sha256(f"{config['seed']}:game:{g['index']}".encode()).hexdigest()[:16],16))
   for ply,uci in enumerate(g['moves']):
    assert not b.is_game_over(claim_draw=True)
    mv=b.parse_uci(uci);assert mv in b.legal_moves
    if ply<config['random_plies']:assert mv==rng.choice(sorted(b.legal_moves,key=lambda m:m.uci()))
    if ply in samples:
     s=samples[ply];assert s['fen']==b.fen() and s['bestmove']==uci
     assert s['position_id']==hashlib.sha256(' '.join(b.fen().split()[:5]).encode()).hexdigest()
    b.push(mv)
   actual=b.outcome(claim_draw=False);source=b.outcome(claim_draw=True)
   assert g['result']==(source.result() if source else '*')
   assert g['termination']==(source.termination.name if source else 'PLY_LIMIT')
   assert source or len(g['moves'])==config['max_plies']
   if actual:c['automatic_end']+=1
   elif source:
    c['optional_claim_end']+=1
    if b.is_repetition(3) or b.is_fifty_moves():c['reached_claim_end']+=1
    else:c['prospective_claim_end']+=1
   else:c['censored_end']+=1
   c['games']+=1;c['legal_plies']+=len(g['moves']);c['recorded_samples']+=len(samples);c['result_'+g['result']]+=1
 print(json.dumps({'status':'N3_EXACT_PILOT_SOURCE_POLICY_AUDIT_ONLY','archive_sha256':EXPECTED,'config':{'source_commit':config.get('source_commit'),'generator_sha256':config.get('generator_sha256'),'engine_sha256':config.get('engine_sha256'),'seed':config['seed'],'nodes':config['nodes'],'max_plies':config['max_plies']},'counts':dict(c),'limitation':'Audit original 100 raw pilot source games and claim-policy terminal only, not larger N3/N4 generation, not independent accepted export-row inventory and not a WDL error rate.'},indent=2))
if __name__=='__main__':main()
