"""tier D: protected positions that appeared after tier C and its update (digests only, bt-canon-1). Sources: played-on calibration games with their full continuations, campaign matches from 2026-12-29 22:00 on, diagnosis positions, own validation files"""
import glob,hashlib,json,re,sys,time,chess,numpy as np
from multiprocessing import Pool
from pathlib import Path
C=Path(__file__).resolve().parents[1]; sys.path[:0]=[str(C/'handover-57'),str(C/'handover-57/trainer')]
import holdout_manifest as H, build_c as B
key=lambda b:b.board_fen()+(' w' if b.turn else ' b'); CUT=time.mktime((2026,12,29,22,0,0,0,0,-1))
def pgn(f):
    n=B.pgn(Path(f)); return Path(f).parent.name+'/'+Path(f).name,n[1],n[2],n[3]
def rows(f): r=np.fromfile(f,np.uint8).reshape(-1,32); return f.replace('\\','/'),len(r),0,np.unique(H.canon_digests(*H.record_boards(r)))
def replay(ms):
    P=set()
    for mv in ms:
        b=chess.Board(); P.add(key(b))
        for m in mv: b.push_uci(m); P.add(key(b))
    return np.unique(B.boards(P))
def playon():   # original movetext (without its result) + continuation, every move checked for legality
    raw=(C/'matches/calib-ccrl/games.pgn').read_text(encoding='utf-8').split('[Event ')[1:]; P=set(); n=0
    for l in open(C/'matches/calib-playon/playon.jsonl'):
        r=json.loads(l); g=raw[r['i']]; fen=re.search(r'\[FEN "(.*?)"',g); b=chess.Board(fen[1] if fen else chess.STARTING_FEN)
        for t in re.sub(r'\{[^}]*\}',' ','\n'.join(x for x in g.split('\n')[1:] if not x.startswith('['))).split():
            t=re.sub(r'^\d+\.+','',t)
            if t and t[0]!='$' and t not in('1-0','0-1','1/2-1/2','*'): b.push_san(t)
        assert len(r['mv'])==r['plies']
        for m in r['mv']:
            m=chess.Move.from_uci(m); assert m in b.legal_moves; b.push(m); P.add(key(b))
        n+=1
    return n,np.unique(B.boards(P))
if __name__=='__main__':
    t0=time.time(); rep=[]; out=[]; D=Path(__file__).parent
    def add(name,d,**k): out.append(d); rep.append(dict(source=name,canonical=len(d),**k)); print(rep[-1],round(time.time()-t0),'s',flush=True)
    n,d=playon(); assert n==343; add('calibration play-on: continuations of 343 games',d,games=n)
    r=[json.loads(l)['mv'] for f in ('stage1','stage2') for l in open(C/f'diag/{f}.jsonl') if '"mv"' in l]; roots=set()
    for mv in r:
        b=chess.Board(); [b.push_uci(m) for m in mv]; roots.add(key(b))
    q=np.unique(B.boards(roots)); (D/'diagnosis-roots.u64').write_bytes(q.astype('<u8').tobytes()); add('diagnosis 30.12.: examined root positions',q,records=len(r))
    F=[f for f in glob.glob(str(C/'matches/*/games.pgn')) if Path(f).stat().st_mtime>CUT]; V=glob.glob(str(C/'pack-*/v*.btd'))
    with Pool(2) as p:
        for a in p.imap_unordered(pgn,sorted(F,key=lambda f:-Path(f).stat().st_size)): add(a[0],a[3],games=a[1],unreadable=a[2])
        for a in p.imap_unordered(rows,V): add('own validation '+'/'.join(a[0].split('/')[-2:]),a[3],rows=a[1])
    d=np.unique(np.concatenate(out)).astype('<u8'); (D/'tierD-positions.u64').write_bytes(d.tobytes()); m=np.fromfile(C/'handover-57/exclusion/tierC-positions.u64','<u8')
    json.dump(dict(version='bt-canon-1',digest='first 8 bytes of SHA-256(canonical key25), little-endian u64, sorted',cut='matches up to '+time.strftime('%F %T'),canonical_positions=len(d),new_against_tierC=int((~np.isin(d,m)).sum()),files={x:hashlib.sha256((D/x).read_bytes()).hexdigest() for x in('tierD-positions.u64','diagnosis-roots.u64')},sources=rep),open(D/'manifest-D.json','w'),indent=1); print('tier D',len(d),'new',int((~np.isin(d,m)).sum()),round(time.time()-t0),'s')
