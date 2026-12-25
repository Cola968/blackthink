#!/usr/bin/env python3
"""Synthetic only; no real source corpus or training."""
import pathlib,sys,random,subprocess,hashlib,time
import chess
from opening_keys import canonical,digest
binary=pathlib.Path(sys.argv[1]).resolve()
rng=random.Random(926041)
def game(seed,length):
 b=chess.Board(); r=random.Random(seed); out=[]
 for _ in range(length):
  moves=sorted(b.legal_moves,key=lambda m:m.uci())
  if not moves or b.is_game_over():break
  m=r.choice(moves);out.append(m.uci());b.push(m)
 return out
def replay(ms):
 b=chess.Board();out=[]
 for n,u in enumerate(ms,1):
  b.push_uci(u)
  if n>=10:out.append((n,canonical(b)))
 return out
fens=[chess.STARTING_FEN,
 'k7/8/8/3pP3/4K3/8/8/8 w - d6 0 1',
 'k7/8/8/3pP3/4K3/8/8/8 w - - 0 1',
 'k7/8/8/3pP3/4K3/8/8/8 w - - 78 90',
 'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1',
 'r3k2r/8/8/8/8/8/8/R3K2R w - - 0 1',
 'r3k2r/8/8/8/8/8/8/R3K2R b - - 0 1',
 '4k3/P7/8/8/8/8/7p/4K3 w - - 0 1']
for i in range(24):
 b=chess.Board()
 for u in game(i,80):
  b.push_uci(u);fens.append(b.fen(en_passant='fen'))
original_fens=list(fens)
for f in original_fens:
 b=chess.Board(f)
 for v in (b.transform(chess.flip_horizontal),b.mirror(),b.mirror().transform(chess.flip_horizontal)):
  fens.append(v.fen(en_passant='fen'))
res=subprocess.run([binary,'--keys'],input='\n'.join(fens)+'\n',text=True,capture_output=True,check=True)
actual=res.stdout.splitlines();expected=[canonical(chess.Board(f)).hex() for f in fens]
assert actual==expected
assert expected[1]==expected[2]==expected[3]
assert expected[4]==expected[5] # castling ignored
assert expected[5]==expected[6] # fully symmetric color mirror makes opposite STM canonical equal
for f,k in zip(fens,actual):
 b=chess.Board(f);assert hashlib.sha256(bytes.fromhex(k)).hexdigest()==digest(b)
# Different opening permutations transpose after candidate path begins.
def pawns(w,b):return [u for k,l in zip(w,b) for u in(k+'2'+k+'3',l+'7'+l+'6')]
a=pawns('abcdefgh','abcdefgh')
h=pawns('dceafhgb','bdcefgah')
candidate=[a]+[game(i+300,80) for i in range(17)]
history=[[h,candidate[3],candidate[3],game(929,10)],[game(930,70),candidate[5],game(931,80)]]
C=[replay(m)for m in candidate];H=[[replay(m)for m in f]for f in history]
expected_block=set();expected_hits=[]
for fi,file in enumerate(H):
 keys={k for hist in file for _,k in hist}
 expected_hits.append(sum(k in {s for c in C for _,s in c} for hist in file for _,k in hist))
 expected_block.update(i for i,rs in enumerate(C)if any(k in keys for _,k in rs))
assert 0 in expected_block
first_a=min(cp for cp,k in C[0] if k in {v for _,v in H[0][0]})
assert first_a>10,(first_a,C[0],H[0][0])
def protocol(history):
 lines=['C '+str(i)+' '+str(len(m))+' '+' '.join(m)for i,m in enumerate(candidate)]+['Z '+str(len(candidate))]
 for i,f in enumerate(history):
  lines+=['F '+str(i)]+['H '+str(len(m))+' '+' '.join(m)for m in f]+['E '+str(i)]
 return '\n'.join(lines+['D'])+'\n'
r=subprocess.run([binary],input=protocol(history),text=True,capture_output=True,check=True)
blocked=set(); fi=-1; witness=[]
for line in r.stdout.splitlines():
 a1=line.split()
 if a1[0]=='Z':
  assert list(map(int,a1[1:4]))==[len(candidate),sum(map(len,candidate)),sum(map(len,C))]
 elif a1[0]=='E':
  fi=int(a1[1]);assert int(a1[2])==len(history[fi]);assert int(a1[3])==sum(map(len,history[fi]))
  assert int(a1[4])==sum(map(len,H[fi]));assert int(a1[6])==expected_hits[fi]
 elif a1[0]=='W':
  i,row,hp,cp=map(int,a1[1:5]); k=bytes.fromhex(a1[5])
  assert i not in blocked and (cp,k)in C[i]and (hp,k)in H[fi][row-1]
  blocked.add(i);witness.append((i,fi,row,hp,cp))
 elif a1[0]=='D':
  assert int(a1[-1])==len(expected_block)
assert blocked==expected_block
for bad in [protocol(history).replace('H 16 ','H 17 ',1),protocol(history).replace('F 0','F 1',1),protocol(history).replace('D\n',''),protocol(history).replace('H 16 ','H 16 e2e5 ',1)]:
 q=subprocess.run([binary],input=bad,text=True,capture_output=True);assert q.returncode!=0
# Measured synthetic throughput only: repeated legal synthetic old paths (no real corpus).
many=[history[0]+history[1]]*48
t=time.perf_counter();q=subprocess.run([binary],input=protocol(many),text=True,capture_output=True,check=True);wall=time.perf_counter()-t
plies=sum(len(m)for f in many for m in f)
print('canonical_exact',len(fens),'SHA256 parity; ignored EP/clock/castling explicit; color+H checked via canonical')
print('join files',len(history),'candidate',len(candidate),'historic rows',sum(map(len,history)),'blocked',sorted(blocked),'late whole-game witness candidate0 ply',first_a)
print('negative protocol 4/4; synthetic throughput',plies,'legal historical plies',round(wall,4),'wall s',round(plies/wall),'plies/s (not corpus rate)')
