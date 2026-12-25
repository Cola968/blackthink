import json,pathlib,hashlib,sys,numpy as np,chess
P=pathlib.Path(__file__).resolve().parent;B=P.parents[1];S=B/'gen17-teacher-strategy-confirm-20261225';sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest();files={'FROZEN-COHORT.jsonl':'ba570f8df0eeae08ef5c54148a2e60aad73707c997f6778931fc98b14c2b07c5','RAW-G13-40K.jsonl':'df0ac33f0dc063d0ba4596195e49b16e5bc6536ec9ae78c04aa8464edf007f89','RAW-G13-80K.jsonl':'d81a5db2c0bd5eeb419f90f3ffd025f5111db448e615fbbe30090971d809bc5e','RAW-G13-160K.jsonl':'13a56c4ca9a6d0332c843d5c0a1ae0c4d8717dfc55c80c1968d1c80a4cce939d','RAW-G13-400K.jsonl':'7391e0f057744b2102b3a64e34e894398a798205febece3ba324eb1c9cdd19bd','RAW-G13-800K.jsonl':'0b7e6951fbd072bcf40d332eaed71788a06c04aaa955c3b18265b5a5e8d712d0'}
for f,h in files.items():assert sha(S/f)==h
co=[json.loads(s) for s in (S/'FROZEN-COHORT.jsonl').read_text().splitlines()];assert len(co)==len({r['game_id'] for r in co})==len({r['network_symmetry_sha256'] for r in co})==704
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
noncapturable_ep_normalizations=0
for i,r in enumerate(co):
 assert r['pilot_id']==i;b=chess.Board();
 for m in r['history_moves']:b.push_uci(m)
 assert b.fen()==r['fen'] and digest(b)==r['network_symmetry_sha256'],i
 if b.fen(en_passant='fen')!=r['fen']:
  assert not b.has_legal_en_passant() and set(b.legal_moves)==set(chess.Board(r['fen']).legal_moves),i; noncapturable_ep_normalizations+=1
short_budget=[]
for nn in (40,80,160,400,800):
 rows=[json.loads(s) for s in (S/f'RAW-G13-{nn}K.jsonl').read_text().splitlines()];assert len(rows)==704 and all(r['idx']==i and 0<r['nodes']<=nn*1000 for i,r in enumerate(rows));short_budget += [dict(requested_nodes=nn*1000,**r) for r in rows if r['nodes']!=nn*1000];assert all(r['depth']==127 for r in rows if r['nodes']!=nn*1000);assert all(chess.Move.from_uci(r['move']) in chess.Board(co[i]['fen']).legal_moves for i,r in enumerate(rows))
 if nn==40:assert all(r['cp']==co[i]['teacher_cp_stm'] and r['move']==co[i]['bestmove'] for i,r in enumerate(rows))
(P/'fixtures.local.tsv').write_text(''.join(r['fen']+'\n' for r in co));print(json.dumps({'fixtures_sha256':sha(P/'fixtures.local.tsv'),'source_sha256':files,'n':704,'all_legal_replay':True,'noncapturable_ep_normalizations':noncapturable_ep_normalizations,'short_budget_rows':short_budget,'exact_reference_budgets':not short_budget,'source_is_quarantined_technical_game_sample':True},indent=2))
