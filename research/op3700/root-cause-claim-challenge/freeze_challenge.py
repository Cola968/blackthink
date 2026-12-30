"""Fresh composed legal histories, disjoint current protected/dedup roots, TB evaluation only."""
import collections,hashlib,json,random,sqlite3
from pathlib import Path
import chess,chess.syzygy,numpy as np
from verify_night_selfplay import sha,orbit
D=Path(__file__).parent.resolve();N=D.parents[1];H=N/'handover-g3';TB=N.parent/'endgame/op3700-200/tb'
gate=H/'quarantine-gate-claimsafe-v2-preswitch-20261230.json';cfg=json.loads(gate.read_text());dp=H/cfg['known_all_digests']['path'];assert sha(dp)==cfg['known_all_digests']['sha256']
dig=np.memmap(dp,dtype='<u8',mode='r');db=sqlite3.connect('file:'+str(H/'night-dedup.sqlite')+'?mode=ro',uri=True,timeout=2)
rng=random.Random(370020261230);tb=chess.syzygy.open_tablebase(str(TB))
# Balanced in reference WDL and legal claim type; material varied randomly, max 4 per stratum/family.
material=['KQvK','KRvK','KPvK','KPvKP','KRvKR','KRPvKR','KRBvKR','KBPvKB','KBvKP','KNvKP','KBNvK','KBBvK']
counts=collections.Counter();fam=collections.Counter();used=set();cases=[];prior=collections.Counter()
def collides(k):
 h=np.uint64(int.from_bytes(hashlib.sha256(k).digest()[:8],'little'));i=np.searchsorted(dig,h)
 return (i<len(dig) and dig[i]==h) or db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone() is not None
def sample_board(t):
 b=chess.Board(None);b.turn=rng.choice([True,False]);squares=rng.sample(range(64),sum(len(s) for s in t.split('v')));i=0
 for side,ch in zip((True,False),t.split('v')):
  for x in ch:
   sq=squares[i];i+=1
   if x=='P' and chess.square_rank(sq) in (0,7):return None
   b.set_piece_at(sq,chess.Piece.from_symbol(x if side else x.lower()))
 if not b.is_valid() or b.outcome(claim_draw=False) is not None:return None
 return b
def reversible(b):
 m=[m for m in b.legal_moves if not b.is_zeroing(m) and not b.gives_check(m)]
 rng.shuffle(m);return m
def cycle(b):
 for a in reversible(b)[:6]:
  c=b.copy();c.push(a)
  for z in reversible(c)[:6]:
   q=c.copy();q.push(z);ar=chess.Move(a.to_square,a.from_square);zr=chess.Move(z.to_square,z.from_square)
   if ar not in q.legal_moves:continue
   q.push(ar)
   if zr not in q.legal_moves:continue
   q.push(zr)
   if q._transposition_key()==b._transposition_key():return [a,z,ar,zr]
 return None
for attempt in range(50000):
 if len(cases)>=36:break
 t=rng.choice(material);start=sample_board(t)
 if start is None:continue
 cy=cycle(start)
 if cy is None:continue
 typ=rng.choice(['CURRENT','PROSPECTIVE']);moves=cy*2 if typ=='CURRENT' else cy+cy[:3];b=start.copy();path={orbit(b)}
 for m in moves:
  assert m in b.legal_moves and b.outcome(claim_draw=False) is None;b.push(m);path.add(orbit(b))
 assert b.outcome(claim_draw=False) is None and b.can_claim_threefold_repetition()
 if (typ=='CURRENT')!=b.is_repetition(3):continue
 try:wdl=tb.probe_wdl(b)
 except KeyError:continue
 if wdl not in (-2,0,2):continue
 stratum=(wdl,typ)
 if counts[stratum]>=6 or fam[(stratum,t)]>=3:continue
 if path&used or any(collides(k) for k in path):prior['collision_rejected']+=1;continue
 witness=None
 if typ=='PROSPECTIVE':
  for m in sorted(b.legal_moves,key=lambda m:m.uci()):
   b.push(m);claim=b.is_repetition(3);b.pop()
   if claim:witness=m.uci();break
  assert witness
 ident=len(cases);counts[stratum]+=1;fam[(stratum,t)]+=1;used|=path
 cases.append(dict(id=ident,material=t,start_fen=start.fen(),moves=[m.uci() for m in moves],root_fen=b.fen(),tb_wdl_stm=wdl,claim_type=typ,witness=witness,root_orbit=orbit(b).hex(),path_orbits=sorted(k.hex() for k in path)))
assert len(cases)==36,counts
out=dict(scope='EVAL_ONLY_COMPOSED_LEGAL_HISTORIES',seed=370020261230,protocol='6 each WDL -2/0/+2 x current/prospective, no prior known/dedup orbit or mutual path overlap; TB board WDL excludes optional claim/history; own engine only for tests',gate_sha=sha(gate),digest_sha=sha(dp),tb_files={p.name:sha(p) for p in TB.glob('*.rtbw')},counts={str(k):v for k,v in counts.items()},prior=dict(prior),cases=cases)
(D/'challenge-manifest.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');(D/'challenge-start-orbits.hex').write_text(''.join(k.hex()+'\n' for k in sorted(used)))
db.close();tb.close();print('FROZEN',len(cases),counts,'paths',len(used),'sha',sha(D/'challenge-manifest.json'))
