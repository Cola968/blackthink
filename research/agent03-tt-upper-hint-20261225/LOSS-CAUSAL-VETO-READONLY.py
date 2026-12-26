import json,pathlib,hashlib,collections,chess
D=pathlib.Path('/workspace/scratch/972cfbcc380e/day25-expansion')
L=D/'loss/run1'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rows=[json.loads(s)for s in (L/'deep.jsonl').read_text().splitlines()]
conf=json.loads((L/'CONFIRM400K.json').read_text())
assert len(rows)==96 and len(conf)==6
index={(r['game_id'],r['ply']):r for r in rows};assert len(index)==96
events=[r for r in rows if r['deep_gap']>=100]
print('all deep rows:',len(rows),'gap events',len(events),'games',len(set(r['game_id']for r in events)))
print('cold shallow already deepest 80k choice',sum(r['shallow']['pv'][0]==r['deep']['pv'][0]for r in events))
print('cold shallow reproduces played',sum(r['shallow']['pv'][0]==r['played']for r in events))
print('all three pruning-toggle moves same as shallow',sum(all(x['pv'][0]==r['shallow']['pv'][0]for x in r.get('toggle_screens',{}).values()) for r in events))
for x in conf:
 r=index[x['game_id'],x['ply']];b=chess.Board(r['fen']);assert x['fen']==r['fen']
 paths=0
 for obj in [r['shallow'],r['played_shallow'],r['deep'],r['forced_actual'],r['forced_alt'],*r['toggle_screens'].values(),x['forced_actual400k'],x['forced_alt80k_at400k'],x['direct400k'],x['forced_new400k']]:
  q=b.copy();pv=obj['pv'];assert pv
  if obj['root']is not None:assert obj['root']==pv[0]
  for u in pv:q.push_uci(u)
  paths+=1
 def desc(u):
  m=chess.Move.from_uci(u);assert m in b.legal_moves
  return {'move':u,'capture':b.is_capture(m),'check':b.gives_check(m),'piece':b.piece_at(m.from_square).symbol()}
 print(x['game_id'],x['ply'],'played',desc(r['played']),'shallow',r['shallow']['pv'][0],'deep80',r['deep']['pv'][0], 'deep400',x['direct400k']['pv'][0],'samegap',x['same_alt_gap400k'],'newgap',x['new_alt_gap400k'],'paths',paths)
for f in ['meta.json','deep.jsonl','positions.jsonl','CONFIRM400K.json','SUMMARY.json']:print('SHA256',f,sha(L/f))
for f in ['agent06-loss-partial-root/RESULT.json','agent06-loss-partial-root/CONFIRM400K.json','corr-timed-loss-audit/REPORT.json','loss-tactical/SCREEN-REPORT.json','loss-tactical/1-5000-orig.log','loss-tactical/1-5000-rootguard.log','rookrace/README.md']:
 p=D/f
 if p.exists():print('SHA256',f,sha(p))
trace=(D/'loss-tactical/1-5000-orig.log').read_text().splitlines()
for a in trace:
 if a.startswith('info string btroot depth 5 '):
  fields=dict(zip(a.split()[3::2],a.split()[4::2]))
  if fields['move'] in ['c5d4','c6d4','d6e7']:print('TRACE',a)
print('COMPLETE INFO',[s for s in trace if s.startswith('info depth ')][-1])
