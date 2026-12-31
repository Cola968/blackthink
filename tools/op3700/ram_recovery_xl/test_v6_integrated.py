import tempfile,pathlib,sqlite3,sys,time,os
import numpy as np,chess
import v6_integrated as v
import v6_checkpoint as c
from verify_night_selfplay import orbit,packed,REC
P=pathlib.Path
def reject(f):
    try:f()
    except (RuntimeError,FileNotFoundError,sqlite3.DatabaseError,ValueError):return
    raise AssertionError('unsafe accepted')
def setup(t):
    base=t/'base.db';db=sqlite3.connect(base);db.execute('create table seen(k blob primary key)');db.execute('create table games(gid integer primary key,seed text unique)');db.execute('insert into seen values(?)',(orbit(chess.Board()),));db.execute('insert into games values(?,?)',(0xD0000008,'999'));db.commit();db.close();base.chmod(0o444)
    a=dict(synthetic_fixture=True,scope='PARENT_INTERRUPTED_PREFIX_SNAPSHOT',controller_exit_verified=False,old_process_exclusion_verified=True,baseline_path=str(base),baseline_sha=c.sha(base),baseline_count=1,wave_max_bytes=1024,gid_nibble=13,gid_min=0xD0000000,gid_max=0xD0000100,seed_min=100,seed_max=1000)
    for k in ('old_process_proof','prefix_proof','known_union','held_gids','archive_index','pool_receipt','used_sources','namespace_proof'):
        p=t/k
        if k=='known_union':p.write_bytes(np.array([0],dtype='<u8').tobytes())
        elif k=='held_gids':p.write_text('321\n')
        elif k=='used_sources':p.write_text('{"gids":[42],"orbits":[]}')
        else:p.write_text('{}')
        a[k]=dict(path=str(p),sha=c.sha(p))
    root=t/'new';v.init(root,a,test=True);return root,base
def plan(w=1,g=0xD0000001,source=123,seed=101):
    b=chess.Board();b.push_uci('d2d4')
    return dict(scope='QUARANTINE_ONLY',wave=w,seconds=90,assignments=[dict(lane=0,cpu=4,budget=10000,game_id_base=g,seed_base=seed,sources=[dict(gid=source,orbit=orbit(b).hex(),index=0)])])
def launched(root,w,t,*,before=False,grant=False):
    sentinel=t/'worker-ran'
    with (t/'log').open('wb') as f:
        p,_=v.spawn_barrier(root,w,0,[sys.executable,'-c',f'import pathlib;pathlib.Path({str(sentinel)!r}).write_text("ran")'],f,test=True,fail_before_receipt=before,fail_before_grant=grant)
        assert p.wait(timeout=10)==0
    assert sentinel.read_text()=='ran';assert c.all_excluded(root,w)
def stage(root,w,t,*,gid=0xD0000001,seed=101,source=123,reason='NATURAL_ELIGIBLE',dupe=False):
    d=c.wave_dir(root,w);p=d/'staged';p.mkdir()
    b=chess.Board();b.push_uci('e2e4');k=packed(b);r=REC.pack(int.from_bytes(k[:8],'little'),k[8:24],0,1,k[24],gid)
    f=p/'QUARANTINE-test.btd';f.write_bytes(r*(2 if dupe else 1))
    ass=c.load(d/'source-plan.json')['assignments'][0];orb=ass['sources'][0]['orbit']
    c.write(p/'manifest.json',dict(status='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY',builder_sha=c.sha(v.__file__),intent_sha=c.sha(d/'intent.json'),plan_sha=c.sha(d/'source-plan.json'),attempts=[dict(gid=gid,seed=seed,source_gid=source,source_orbit=orb,reason=reason)],rows=2 if dupe else 1,btd_files=[f.name],file_sha={f.name:c.sha(f)},raw_proof=[dict(path=x,sha=c.sha(d/x)) for x in ('intent.json','source-plan.json')]))
with tempfile.TemporaryDirectory() as td:
    t=P(td);root,base=setup(t);before=c.sha(base)
    with c.locked(root):
        reject(lambda:v.reserve_plan(root,plan(source=42),test=True));reject(lambda:v.reserve_plan(root,plan(source=321),test=True));reject(lambda:v.reserve_plan(root,plan(g=0xC0000001),test=True));reject(lambda:v.reserve_plan(root,plan(g=0xD0000008),test=True))
        w,_=v.reserve_plan(root,plan(),test=True);launched(root,w,t);stage(root,w,t)
        reject(lambda:v.commit_stage(root,w,crash='precommit'));db=v.conn(root);assert db.execute('select count(*) from games').fetchone()==(0,) and db.execute('select count(*) from seen').fetchone()==(0,);db.close()
        reject(lambda:v.reconcile(root,w));reject(lambda:v.commit_stage(root,w,crash='postcommit'));db=v.conn(root);assert db.execute('select count(*) from games').fetchone()==(1,) and db.execute('select count(*) from seen').fetchone()==(1,);db.close()
        v.reconcile(root,w);v.reconcile(root,w);reject(lambda:v.reserve_plan(root,plan(w=2,source=124),test=True))
        archive=t/'good.zip';receipt=v.build_archive(root,w,archive);receipt.update(owner_only=True,library_id='synthetic')
        reject(lambda:v.acknowledge_archive(root,w,archive,dict(receipt,owner_only=False)))
        reject(lambda:v.acknowledge_archive(root,w,archive,receipt,crash='receipt'));v.resume_archive(root,w)
        assert c.load(root/'status.json')['next_wave']==2 and c.load(root/'status.json')['count']==2
        reject(lambda:v.reserve_plan(root,plan(w=2),test=True));assert c.sha(base)==before
for before,grant in ((True,False),(False,True)):
    with tempfile.TemporaryDirectory() as td:
        t=P(td);root,base=setup(t)
        with c.locked(root):
            w,_=v.reserve_plan(root,plan(),test=True);reject(lambda:launched(root,w,t,before=before,grant=grant));assert not (t/'worker-ran').exists();reject(lambda:v.reserve_plan(root,plan(w=2),test=True))
            if before:reject(lambda:c.all_excluded(root,w))
for mode in ('dupe','held','seed','tamper'):
    with tempfile.TemporaryDirectory() as td:
        t=P(td);root,base=setup(t)
        with c.locked(root):
            w,_=v.reserve_plan(root,plan(),test=True);launched(root,w,t)
            stage(root,w,t,dupe=mode=='dupe',reason='HELD_AMBIGUOUS' if mode=='held' else 'NATURAL_ELIGIBLE',seed=102 if mode=='seed' else 101)
            if mode=='tamper':(c.wave_dir(root,w)/'staged'/'QUARANTINE-test.btd').write_bytes(b'tampered')
            reject(lambda:v.commit_stage(root,w));db=v.conn(root);assert db.execute('select count(*) from games').fetchone()==(0,) and db.execute('select count(*) from seen').fetchone()==(0,);db.close()
print('PASS integrated overlay: held/prior/nibble ID reject, launch barrier EOF before receipt & grant, atomic game+key+marker rollback/postcommit recovery, archive receipt recovery, duplicate/held/seed/tampered file fail-closed, sealed baseline unchanged.')
