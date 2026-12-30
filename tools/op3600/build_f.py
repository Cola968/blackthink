"""tier F: positions of all campaign matches finished or running since tier D (digests only, bt-canon-1). build_f.py [--send]   --send uploads to the private draft release and tells Ram the count and SHA"""
import glob,hashlib,json,os,subprocess,sys,time,numpy as np
from multiprocessing import Pool
from pathlib import Path
C=Path(__file__).resolve().parents[1]; D=Path(__file__).parent; sys.path[:0]=[str(C/'handover-57'),str(C/'handover-57/trainer')]
import build_c as B
CUT=os.path.getmtime(D/'manifest-D.json')-3*3600; TAG='ram-handover-g3e04-20261229'; R='Cola968/blackthink'
def pgn(f): n=B.pgn(Path(f)); return Path(f).parent.name+'/'+Path(f).name,n[1],n[2],n[3]
if __name__=='__main__':
    t0=time.time(); F=[f for n in ('games','A','B') for f in glob.glob(str(C/f'matches/*/{n}.pgn')) if os.path.getmtime(f)>CUT]; rep=[]; out=[]
    with Pool(2) as p:
        for a in p.imap_unordered(pgn,sorted(F,key=lambda f:-Path(f).stat().st_size)): rep.append(dict(source=a[0],games=a[1],unreadable=a[2],canonical=len(a[3]))); out.append(a[3]); print(rep[-1],round(time.time()-t0),'s',flush=True)
    u=np.unique(np.concatenate(out)).astype('<u8'); d=np.fromfile(D/'tierD-positions.u64','<u8'); b=u.tobytes(); h=hashlib.sha256(b).hexdigest(); (D/'tierF-positions.u64').write_bytes(b)
    m=dict(tier='F',created=time.strftime('%F %T'),digests=len(u),new_against_D=int(len(np.setdiff1d(u,d))),sha256=h,sources=rep); (D/'manifest-F.json').write_text(json.dumps(m,indent=1)); print(len(u),m['new_against_D'],h,flush=True)
    (C/'exclude-extra').mkdir(exist_ok=True); (C/'exclude-extra/tierF-positions.u64').write_bytes(b)
    if '--send' in sys.argv:
        subprocess.run(['gh','release','upload',TAG,str(D/'tierF-positions.u64'),str(D/'manifest-F.json'),'-R',R,'--clobber'],check=True)
        t=f"<!-- BT-MSG 1 -->\n**ID:** BT-CLAUDE-TIERF-{time.strftime('%Y%m%dT%H%M')}\n**Von:** Claude (Operation 3700)\n**An:** Ram Dotman\n**Typ:** tier F, all matches since tier D including the external games (sent by a script)\n\n`tierF-positions.u64` and `manifest-F.json` are in the private draft: {len(u)} digests, {m['new_against_D']} new against tier D, {sum(x['games'] for x in rep)} games, SHA-256 `{h}`. Please add it before the 01:00 gate and to all sets already delivered.\n"
        subprocess.run(['gh','issue','comment','57','-R',R,'--body',t],check=True)
