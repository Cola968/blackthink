"""Optional real-key overlay primitive; isolated and independently tested.
No real baseline writes or engine execution. A caller must integrate into V6 transaction."""
import os,pathlib,sqlite3,struct,hashlib
import numpy as np
from verify_night_selfplay import orbit,board_from_key,REC
from v6_checkpoint import req,pin
P=pathlib.Path
def ro_baseline(db,path,digest,expected_count):
    p=pin(path,digest).resolve()
    # Immutable snapshot only, never attach legacy live DB. Require actual readonly file and no journal siblings.
    req(not p.stat().st_mode&0o222 and p.stat().st_nlink==1,'baseline not sealed')
    req(not any(P(str(p)+s).exists() for s in ('-wal','-shm','-journal')),'baseline sidecar')
    db.execute('attach database ? as prior',(p.as_uri()+'?mode=ro&immutable=1',))
    req(db.execute('pragma prior.quick_check').fetchone()==('ok',),'baseline integrity')
    req(db.execute('select count(*) from prior.seen').fetchone()[0]==expected_count,'baseline count')
    req(db.execute('select min(length(k)),max(length(k)) from prior.seen').fetchone()==(25,25),'baseline key size')
    req(pin(p,digest)==p,'baseline changed')
    return p
def create_overlay(db):
    db.execute('CREATE TABLE IF NOT EXISTS seen(k BLOB PRIMARY KEY CHECK(length(k)=25)) WITHOUT ROWID')
    db.execute('CREATE TABLE IF NOT EXISTS games(gid INTEGER PRIMARY KEY,seed TEXT UNIQUE)')
    db.execute('CREATE TABLE IF NOT EXISTS marker(wave INTEGER PRIMARY KEY,manifest_sha TEXT UNIQUE)')
def btd_keys(path,known,held,assigned):
    # Derive exact canonical key from physical BTD itself; no reliance on rows.json supplied by producer.
    p=P(path);req(p.stat().st_size%REC.size==0,'bad BTD size')
    with p.open('rb') as f:
        while r:=f.read(REC.size):
            occ,pieces,cp,wdl,stm,gid=REC.unpack(r)
            req(stm in (0,1) and wdl in (0,1,2) and abs(cp)<4000,'bad record value')
            req(gid in assigned and gid not in held,'unknown/held generated gid')
            k=orbit(board_from_key(struct.pack('<Q16sB',occ,pieces,stm)))
            d=np.uint64(int.from_bytes(hashlib.sha256(k).digest()[:8],'little'))
            i=int(np.searchsorted(known,d));req(i==len(known) or known[i]!=d,'protected key')
            yield k,gid
def commit_overlay(db,wave,manifest_sha,rows,assignments):
    """Atomic novelty + game identity + marker. Prior is attached read-only."""
    req(len(set(assignments.values()))==len(assignments),'seed reuse')
    with db:
        req(not db.execute('select 1 from marker where wave=?',(wave,)).fetchone(),'wave already committed')
        cnt=0;seen_g=set()
        for k,g in rows:
            req(len(k)==25 and g in assignments,'row identity mismatch')
            req(not db.execute('select 1 from prior.seen where k=?',(k,)).fetchone(),'prior duplicate')
            if g not in seen_g:
                s=str(assignments[g]);req(not db.execute('select 1 from prior.games where gid=? or seed=?',(g,s)).fetchone(),'prior game/seed reuse')
                db.execute('insert into games values (?,?)',(g,s));seen_g.add(g)
            db.execute('insert into seen values(?)',(k,));cnt+=1
        db.execute('insert into marker values(?,?)',(wave,manifest_sha))
    return cnt
