"""All frozen source ZIP historical test PGNs, read-only unless --out supplied."""
import argparse, collections, hashlib, io, json, sqlite3, struct, zipfile
from pathlib import Path
import numpy as np
import chess, chess.pgn
from verify_night_selfplay import orbit, sha

EXPECTED='1aa15932104caef11a5272cd9f633f4ba3541a2a839426b3fab52ae58b0c1d06'
def canonical(b):
    pos=[(sq,int(t)-1+(0 if c else 6)) for c in (True,False) for t in range(1,7) for sq in chess.scan_forward(b.pieces_mask(t,c))]
    ks=[]
    for flip,swap in ((0,False),(7,False),(56,True),(63,True)):
        occ=0;n=bytearray(16)
        for i,(sq,v) in enumerate(sorted((s^flip,(t+6)%12 if swap else t) for s,t in pos)):
            occ|=1<<sq;n[i//2]|=v<<(4*(i%2))
        ks.append(struct.pack('<Q16sB',occ,n,int((not b.turn)^swap)))
    return min(ks)
def digest(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def in_union(path,ks):
    arr=np.memmap(path,mode='r',dtype='<u8');d=np.fromiter((digest(k) for k in ks),dtype='<u8',count=len(ks))
    i=np.searchsorted(arr,d);return (i<len(arr))&(arr[np.minimum(i,len(arr)-1)]==d)
def main():
    a=argparse.ArgumentParser();a.add_argument('archive',type=Path);a.add_argument('--group',choices=['v0.2','v0.3','v0.4','v0.5','all'],default='all');a.add_argument('--prior',type=Path,required=True);a.add_argument('--current',type=Path,required=True);a.add_argument('--db',type=Path);a.add_argument('--out',type=Path);a.add_argument('--new-out',type=Path);a=a.parse_args()
    assert sha(a.archive)==EXPECTED
    z=zipfile.ZipFile(a.archive)
    names=[n for n in z.namelist() if '/docs/test-logs/' in n and n.endswith('.pgn')]
    assert len(names)==58
    if a.group!='all':names=[n for n in names if '/test-logs/'+a.group+'/' in n]
    totalkeys=set(); reports={}; parity=0; positions=0
    for name in sorted(names):
        raw=z.read(name); f=io.StringIO(raw.decode('utf-8-sig'));keys=set()
        recorded=collections.Counter();term=collections.Counter();games=0;plies=0;issues=collections.Counter()
        while (g:=chess.pgn.read_game(f)) is not None:
            games+=1;b=g.board()
            if g.errors:issues['parser_errors']+=1
            if not b.is_valid():issues['invalid_initial']+=1;continue
            k=canonical(b);assert k==orbit(b);parity+=1;keys.add(k)
            for m in g.mainline_moves():
                if not m in b.legal_moves:issues['illegal_move']+=1;break
                if b.is_game_over(claim_draw=False):issues['move_after_auto_terminal']+=1
                b.push(m);k=canonical(b);keys.add(k);plies+=1;positions+=1
                if positions%1024==0:assert k==orbit(b);parity+=1
            recorded[g.headers.get('Result','?')]+=1;term[g.headers.get('Termination','unrecorded')]+=1
        totalkeys.update(keys); ks=sorted(keys)
        report=dict(name=name,sha256=hashlib.sha256(raw).hexdigest(),games=games,plies=plies,distinct_orbits=len(keys),results=recorded,terminations=term,issues=issues,prior_ABC_members=int(in_union(a.prior,ks).sum()),current_members=int(in_union(a.current,ks).sum()))
        reports[name]=report;print(json.dumps(report,sort_keys=True),flush=True)
    ks=sorted(totalkeys); prior=in_union(a.prior,ks);current=in_union(a.current,ks);assert not np.any(prior&~current)
    new=[k for k,exists in zip(ks,current) if not exists]
    oldrows=0;newrows=0
    if a.db:
        with sqlite3.connect(f'file:{a.db}?mode=ro',uri=True) as db:
            total=db.execute('SELECT count(*) FROM seen').fetchone()[0]
            for k,existing in zip(ks,current):
                if db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone():
                    oldrows+=1;newrows+=int(not existing)
    def hexlines(keys):return ''.join(k.hex()+'\n' for k in keys).encode()
    full=hexlines(ks);fresh=hexlines(new)
    for path,b in ((a.out,full),(a.new_out,fresh)):
        if path:
            with path.open('xb') as f:f.write(b)
    print(json.dumps(dict(status='EVAL_ONLY_PARTIAL_HISTORICAL_SOURCE_SCOPE',group=a.group,files=len(names),total_games=sum(r['games'] for r in reports.values()),legal_plies=sum(r['plies'] for r in reports.values()),encoder_parity=parity,distinct_orbits=len(ks),prior_ABC_members=int(prior.sum()),prior_ABC_missing=len(ks)-int(prior.sum()),current_members=int(current.sum()),new_missing=len(new),full_sha256=hashlib.sha256(full).hexdigest(),new_sha256=hashlib.sha256(fresh).hexdigest(),db_rows=total if a.db else None,db_matches=oldrows,db_new_matches=newrows,issues={n:r['issues'] for n,r in reports.items() if r['issues']}),indent=2,sort_keys=True),flush=True)
if __name__=='__main__':main()
