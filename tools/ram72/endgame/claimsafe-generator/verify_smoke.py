"""EVAL_ONLY independent replay/provenance of native generator smoke logs and BTD."""
import pathlib,collections,json,chess
from verify_night_selfplay import packed,REC,orbit,sha
p=pathlib.Path(__file__).parent/'smoke-eval-only';expected=collections.Counter();keys=set();games=0;plies=0;claims=0
for f in p.glob('games-*.txt'):
 for l in f.open():
  if not l.strip():continue
  schema,gid,typ,root,prefix,start,moves,result,term,status,raw_n,written,events,label_log=l.rstrip('\n').split('|')
  assert schema=='claimsafe-v1' and status=='NATURAL_ELIGIBLE' and int(result) in (0,1,2)
  b=chess.Board(root);keys.add(orbit(b))
  event={int(e.split(':',1)[0]):e for e in events.split(';') if e}
  labels={int(e.split(':',1)[0]):e.split(':')[1:] for e in label_log.split(';') if e}
  assert len(labels)==int(raw_n)
  for i,u in enumerate(prefix.split()+moves.split()):
   assert b.outcome(claim_draw=False) is None
   ev=event.pop(i,None);fifty=b.can_claim_fifty_moves();three=b.can_claim_threefold_repetition();assert bool(ev)==(fifty or three)
   if ev:claims+=1 # native smoke has no claims; explicit claim fixture tests cover witnesses
   if i==len(prefix.split()):assert b.fen(en_passant='fen')==start
   j=i-len(prefix.split());m=b.parse_uci(u);assert m in b.legal_moves
   if j in labels and i>=len(prefix.split()):
    cp,dep,n,completed,played=labels[j];assert completed==played==u and int(dep)>0 and int(n)>=10000
    k=packed(b);wdl=int(result) if k[24]==0 else 2-int(result)
    raw=REC.pack(int.from_bytes(k[:8],'little'),k[8:24],int(cp),wdl,k[24],int(gid));expected[raw]+=1
   b.push(m);keys.add(orbit(b));plies+=1
  o=b.outcome(claim_draw=False);assert o is not None and not event
  assert o.termination.name=='CHECKMATE' and term=='mate' and int(result)==(2 if o.winner else 0)
  assert int(written)<=int(raw_n);games+=1
actual=collections.Counter()
for f in p.glob('*.btd'):
 b=f.read_bytes();assert len(b)%REC.size==0
 for i in range(0,len(b),REC.size):actual[b[i:i+REC.size]]+=1
assert all(v<=expected[k] for k,v in actual.items())
assert sum(actual.values())==50
(p/'eval-only-orbits.hex').write_text(''.join(k.hex()+'\n' for k in sorted(keys)))
r={'scope':'EVAL_ONLY; smoke uses tiny artificial exclusion fixture, never train','games':games,'legal_plies':plies,'claim_events':claims,'raw_selected':sum(expected.values()),'actual_btd_rows':sum(actual.values()),'eval_keys':len(keys),'eval_keys_sha':sha(p/'eval-only-orbits.hex'),'logs_sha':{f.name:sha(f) for f in p.glob('games-*.txt')}}
(p/'verified.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(r,indent=2))
