import json,sys,subprocess,pathlib,os,hashlib,collections
import chess
assert os.sched_getaffinity(0)=={7}
D=pathlib.Path('/tmp/AG03-SEE-AUDIT-20261230')
P=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/calibration/failure-screen-20261230/see-promotion-fix')
N=P.parents[2]/'night';sys.path.insert(0,str(N))
from verify_night_selfplay import orbit
V=[0,100,310,330,500,950,20000]
spec=[
('new_pin_opponent','4k3/4n3/8/3p4/4P3/8/8/K3R3 w - - 0 1','e4d5',100),
('new_pin_own','4r2k/8/2p5/3p4/4P3/4N3/8/4K3 w - - 0 1','e4d5',0),
('ep_new_pin','4k3/4b3/8/3pP3/8/8/7K/4R3 w - d6 0 1','e5d6',100),
('lost_pin','4k3/4n3/8/4Rp2/8/8/8/K7 w - - 0 1','e5f5',-400),
('along_pin','4k3/4r3/4p3/4R3/8/8/8/K7 w - - 0 1','e5e6',-400),
('king_pinned_guard','4r3/8/8/8/7k/6p1/4N2P/4K3 w - - 0 1','h2g3',100),
('king_unprotected','8/8/8/8/7k/6p1/7P/4K3 w - - 0 1','h2g3',0),
('dynamic_xray','7k/1b6/2p5/3p4/4P3/8/6B1/K7 w - - 0 1','e4d5',0),
('initial_xray','3r3k/8/8/3p4/8/8/3Q4/K2R4 w - - 0 1','d2d5',-350),
('ep_rook_xray','k7/8/8/3pP3/8/8/7K/3r4 w - d6 0 1','e5d6',0),
('promotion_reply_325','2r3Q1/7P/8/2p5/1kPp4/8/p4PK1/8 b - - 0 67','c8g8',-400),
]
for p,val in [('q',1350),('r',900),('b',730),('n',710)]:spec.append(('initial_promotion_'+p,'k6r/6P1/8/8/8/8/8/K7 w - - 0 1','g7h8'+p,val))
keys=set(); cases=[]
def gain(b,m):
 return (100 if b.is_en_passant(m) else V[b.piece_type_at(m.to_square) or 0]) +(V[m.promotion]-100 if m.promotion else 0)
def tree(b,target,first,total,paths,path):
 keys.add(orbit(b))
 possible=[total]; paths.append({'moves':path,'sum':total})
 for m in b.legal_moves:
  if m.to_square!=target or not b.is_capture(m):continue
  delta=gain(b,m)*(1 if b.turn==first else -1)
  b.push(m);possible.append(tree(b,target,first,total+delta,paths,path+[m.uci()]));b.pop()
 return (max if b.turn==first else min)(possible)
for k,f,u,e in spec:
 b=chess.Board(f);m=chess.Move.from_uci(u)
 for mirrored in [False,True]:
  if mirrored:
   b=b.mirror();m=chess.Move(chess.square_mirror(m.from_square),chess.square_mirror(m.to_square),promotion=m.promotion)
  assert b.is_valid() and m in b.legal_moves,(k,b.fen(),m.uci(),b.status())
  keys.add(orbit(b));first=b.turn;g=gain(b,m);fen=b.fen();q=b.copy();q.push(m);paths=[]
  a=tree(q,m.to_square,first,g,paths,[m.uci()]);assert e==a,(k,e,a,paths)
  cases.append({'category':k,'mirror':mirrored,'fen':fen,'move':m.uci(),'reference':a,'paths':paths})
assert len(cases)==30
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
pins={'blackthink-see-base':'51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f','blackthink-see-promo':'11b4ce0416d849d5b41d340e0888a9f19c30b930ab1ed0b519e0eae1a64d2142'}
for n,pin in pins.items():assert sha(P/n)==pin
cmd=''.join('position fen '+r['fen']+'\nsee '+r['move']+'\n' for r in cases)+'quit\n'
for arm,exe in [('old','blackthink-see-base'),('patched','blackthink-see-promo')]:
 r=subprocess.run([P/exe],input=cmd,text=True,capture_output=True,timeout=20,check=True)
 (D/(arm+'.txt')).write_text(r.stdout+'\nSTDERR\n'+r.stderr)
 see=[int(x.split()[-1]) for x in r.stdout.splitlines() if x.startswith('info string see ')]
 assert len(see)==len(cases)
 for c,v in zip(cases,see):c[arm]=v
# Existing precompiled threshold probe filters on this tag; categories live in cases.json, no claim of random sampling.
for arm,exe in [('old','test-threshold-original'),('patched','test-threshold-patched')]:
 for i,c in enumerate(cases):
  q=D/'probe.tsv';q.write_text(f"{c['fen']}|{c['move']}|{c['reference']}|PROMO_RANDOM\n")
  r=subprocess.run([P/exe,q],capture_output=True,text=True,timeout=4,check=True);c[arm+'_threshold']=json.loads(r.stdout);assert c[arm+'_threshold']['cases']==1
(D/'eval-only-orbits.hex').write_text(''.join(k.hex()+'\n' for k in sorted(keys)))
(D/'cases.json').write_text(json.dumps(cases,indent=2)+'\n')
out={'cases':len(cases),'old_value_mismatches':sum(c['old']!=c['reference'] for c in cases),'patched_value_mismatches':sum(c['patched']!=c['reference'] for c in cases),'keys':len(keys),'categories':{c['category']:[c['reference'],c['old'],c['patched']] for c in cases if not c['mirror']},'threshold_totals':{a:{k:sum(c[a+'_threshold'][k] for c in cases)for k in ['threshold_checks','false_negative','false_positive','nonmonotone','value_mismatches']}for a in ['old','patched']},'probe_sha':{a:sha(P/a) for a in ['test-threshold-original','test-threshold-patched']},'exe_sha':pins,'cases_sha':sha(D/'cases.json'),'keys_sha':sha(D/'eval-only-orbits.hex')}
(D/'report.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))

