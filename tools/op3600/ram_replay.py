"""independent check of Ram's 1,000 sample games: legal moves, real game end, result, every kept row against the replayed board and the recorded score; then a random part searched again with our frozen engine (same history, tables kept)"""
import json,random,re,subprocess,sys,time,zipfile,collections,numpy as np,chess
from pathlib import Path
C=Path(__file__).resolve().parent; F=C/'final/candidate-g3-e04'; z=zipfile.ZipFile(C/'ram-g4/ram-g4-v2-audit-sample-and-provenance-20261230.zip'); t0=time.time(); bad=collections.Counter(); ex=[]
G=[json.loads(l) for l in z.open('initial/sealed-games-original.jsonl')]; R=collections.defaultdict(list); n=0
for l in z.open('initial/sealed-row-provenance.jsonl'): r=json.loads(l); R[r['gid']].append(r)
def bset(b,x):
    o=int.from_bytes(x[:8],'little'); m=b.piece_map(); q=0
    if o!=b.occupied: return False
    for j,s in enumerate(chess.scan_forward(o)):
        p=x[8+j//2]>>(4*(j%2))&15; a=m[s]
        if p!=a.piece_type-1+(0 if a.color else 6): return False
    return x[27]==(0 if b.turn else 1)
plies=0; off=collections.Counter()
for g in G:
    b=chess.Board(g['initial_fen']); mv=g['prefix']+[s['uci'] for s in g['search']]; B=[]; ok=True
    for i,m in enumerate(mv):
        B.append(b.copy(stack=False)); u=chess.Move.from_uci(m)
        if u not in b.legal_moves: bad['illegal move']+=1; ok=False; break
        if b.is_game_over(claim_draw=False): bad['played on after the end']+=1; ok=False; break
        b.push(u); plies+=1
    if not ok: continue
    o=b.outcome(claim_draw=False)
    if o is None or o.termination.name!=g['termination'] or o.result()!=g['result']: bad['end or result wrong']+=1; ex.append((g['game_id'],str(o),g['termination'],g['result']))
    if b.fen()!=g['final_fen'] and b.fen(en_passant='fen')!=g['final_fen']: bad['final position differs']+=1
    if any(s['nodes']<g['budget']*.98 and not s['aligned'] for s in g['search']): bad['short search']+=1
    w={'1-0':2,'0-1':0,'1/2-1/2':1}[g['result']]; k=len(g['prefix'])
    for r in R.get(g['game_id'],[]):
        x=bytes.fromhex(r['row_hex']); n+=1; p=r['source_ply']; hit=[d for d in (0,k,-1) if 0<=p+d<len(B) and bset(B[p+d],x)]
        if not hit: bad['row not on the board of its ply']+=1; continue
        d=hit[0]; off[d]+=1; cp=int.from_bytes(x[24:26],'little',signed=True); s=g['search'][p+d-k] if p+d>=k else None
        if s is None or s['cp']!=cp: bad['row score differs from the record']+=1; ex.append((g['game_id'],p,cp,s and s['cp']))
        if x[26]!=(w if x[27]==0 else 2-w): bad['row result wrong']+=1
        if int.from_bytes(x[28:32],'little')!=g['game_id']&0xffffffff: bad['row game id differs']+=1
print('games',len(G),'plies',plies,'rows',n,'ply offset',dict(off),'PROBLEMS',dict(bad),ex[:4],round(time.time()-t0),'s',flush=True)
rng=random.Random(20261230); S=[g for q in (10000,20000) for g in rng.sample([g for g in G if g['budget']==q],int(sys.argv[1]))]; e=subprocess.Popen([str(F/'blackthink.exe')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); say=lambda x:(e.stdin.write(x+'\n'),e.stdin.flush()); say(f"setoption name EvalFile value {(F/'g3-e04.bnn').as_posix()}\nsetoption name Hash value 64"); T=collections.Counter(); D=[]
for g in S:
    say('ucinewgame'); mv=list(g['prefix'])
    for s in g['search']:
        say(f"position startpos moves {' '.join(mv)}\ngo nodes {g['budget']}"); cp=None
        for l in e.stdout:
            if (m:=re.search(r'score (cp|mate) (-?\d+)',l)) and 'bound' not in l: cp=(m[1],int(m[2]))
            if l.startswith('bestmove'): break
        T['searches']+=1; T['same move']+=l.split()[1]==s['uci']
        if cp and cp[0]=='cp': T['cp compared']+=1; T['same cp']+=cp[1]==s['cp']; D.append(abs(cp[1]-s['cp']))
        mv.append(s['uci'])
say('quit'); print('searched again',len(S),'games',dict(T),'median |diff|',np.median(D),'95 %',np.percentile(D,95),round(time.time()-t0),'s')
