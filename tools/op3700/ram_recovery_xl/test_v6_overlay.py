import tempfile,pathlib,sqlite3,hashlib,struct
import chess,numpy as np
from v6_overlay import *
from verify_night_selfplay import packed
def reject(f):
    try:f()
    except (RuntimeError,ValueError,sqlite3.DatabaseError):return
    raise AssertionError('unsafe accepted')
def record(b,gid,wdl=1):
    k=packed(b);return REC.pack(int.from_bytes(k[:8],'little'),k[8:24],0,wdl,k[24],gid)
with tempfile.TemporaryDirectory() as td:
    t=pathlib.Path(td);p=t/'baseline.db';db=sqlite3.connect(p);create_overlay(db);board=chess.Board();old=orbit(board);db.execute('insert into seen values(?)',(old,));db.execute('insert into games values(?,?)',(15,'66'));db.commit();db.close()
    dst=sqlite3.connect(t/'new.db',uri=True);create_overlay(dst);digest=pin(p,hashlib.sha256(p.read_bytes()).hexdigest());s=hashlib.sha256(p.read_bytes()).hexdigest()
    reject(lambda:ro_baseline(dst,p,s,1));p.chmod(0o444);ro_baseline(dst,p,s,1)
    reject(lambda:dst.execute('insert into prior.seen values(?)',(b'Q'*25,)))
    b=chess.Board();b.push_uci('e2e4');f=t/'row.btd';f.write_bytes(record(b,7))
    k=orbit(b);empty=np.array([],dtype='<u8');held=np.array([int.from_bytes(hashlib.sha256(k).digest()[:8],'little')],dtype='<u8')
    reject(lambda:list(btd_keys(f,held,set(),{7})));reject(lambda:list(btd_keys(f,empty,{7},{7})));reject(lambda:list(btd_keys(f,empty,set(),{8})))
    f.write_bytes(record(b,7,255));reject(lambda:list(btd_keys(f,empty,set(),{7})));f.write_bytes(record(b,7))
    rows=list(btd_keys(f,empty,set(),{7}));assert rows==[(k,7)]
    reject(lambda:commit_overlay(dst,1,'bad',[(old,7)],{7:22}))
    reject(lambda:commit_overlay(dst,1,'bad',[(k,15)],{15:22}))
    reject(lambda:commit_overlay(dst,1,'bad',[(k,7)],{7:66}))
    reject(lambda:commit_overlay(dst,1,'bad',[(k,7),(k,7)],{7:22}))
    assert dst.execute('select count(*) from seen').fetchone()==(0,)
    assert commit_overlay(dst,1,'ok',rows,{7:22})==1
    reject(lambda:commit_overlay(dst,1,'ok',rows,{7:22}));assert dst.execute('select count(*) from seen').fetchone()==(1,)
    assert hashlib.sha256(p.read_bytes()).hexdigest()==s
print('PASS overlay: sealed readonly baseline, direct BTD canonical derivation, exact prior duplication, known hold, invalid WDL, unknown/held GID, seed reuse, transactional rollback, exact marker and unchanged base.')
