import tempfile,pathlib,sqlite3,subprocess,sys,zipfile
import v6_checkpoint as c
P=pathlib.Path
def reject(f):
    try:f()
    except (RuntimeError,FileNotFoundError,sqlite3.IntegrityError):return
    raise AssertionError('unsafe operation accepted')
def setup(t):
    base=t/'base.db'; db=sqlite3.connect(base);db.execute('create table seen(k blob primary key)');db.execute('insert into seen values(?)',(b'old',));db.commit();db.close()
    a=dict(synthetic_fixture=True,scope='PARENT_INTERRUPTED_PREFIX_SNAPSHOT',controller_exit_verified=False,old_process_exclusion_verified=True,baseline_sha=c.sha(base),baseline_count=1,wave_max_bytes=1024,gid_prefix='G6:',seed_prefix='S6:')
    for k in ('old_process_proof','prefix_proof','known_union','held_gids','archive_index','pool_receipt','used_sources'):
        p=t/k;p.write_text('held\n' if k=='held_gids' else '{"gids":["prior"],"orbits":["oldorbit"]}' if k=='used_sources' else '{}');a[k]=dict(path=str(p),sha=c.sha(p))
    root=t/'new';c.init(root,a,base,test=True);return root,base
def ass(g='source',o='orbit'):return [dict(gid='G6:1',seed='S6:1',source_gid=g,source_orbit=o,budget=10000,lane=0)]
def ready(root,w):
    p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(.4)'],start_new_session=True)
    ident=c.identity(p.pid);c.record_spawn(root,w,0,ident)
    reject(lambda:c.all_excluded(root,w));p.wait();assert c.all_excluded(root,w)
def staged(root,t,w):
    f=t/'file.btd';f.write_bytes(b'0'*32);r=t/'proof';r.write_text('independent synthetic result')
    proof=dict(status='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY',intent_sha=c.sha(c.wave_dir(root,w)/'intent.json'),receipt_path=str(r),receipt_sha=c.sha(r))
    c.stage(root,w,{'QUARANTINE-test.btd':f},['beef'],proof)
with tempfile.TemporaryDirectory() as td:
    t=P(td);root,base=setup(t);before=c.sha(base)
    with c.locked(root):
        reject(lambda:c.intent(root,ass('prior'),test=True));reject(lambda:c.intent(root,ass('held'),test=True));reject(lambda:c.intent(root,ass(o='oldorbit'),test=True))
        w,_=c.intent(root,ass(),test=True);reject(lambda:c.all_excluded(root,w));reject(lambda:c.reconcile(root,w));ready(root,w);staged(root,t,w)
        reject(lambda:c.commit(root,w,crash='precommit'));db=c.connect(root);assert c.count(db)==1;db.close()
        reject(lambda:c.reconcile(root,w))
        reject(lambda:c.commit(root,w,crash='postcommit'));db=c.connect(root);assert c.count(db)==2;db.close()
        c.reconcile(root,w);c.reconcile(root,w);reject(lambda:c.intent(root,ass('new','neworb'),test=True))
        a=t/'archive.zip';d=c.wave_dir(root,w)
        with zipfile.ZipFile(a,'w') as z:
            for f in [d/'intent.json',*(d/'verified').iterdir()]:z.write(f,str(f.relative_to(d)))
        r=dict(owner_only=True,library_id='synthetic',marker=c.load(root/'status.json')['marker'],local_sha=c.sha(a),bytes=a.stat().st_size)
        bad=dict(r,owner_only=False);reject(lambda:c.archive_ack(root,w,a,bad))
        badarchive=t/'bad.zip'
        with zipfile.ZipFile(badarchive,'w') as z:z.writestr('intent.json','forged')
        reject(lambda:c.archive_ack(root,w,badarchive,dict(r,local_sha=c.sha(badarchive),bytes=badarchive.stat().st_size)))
        c.archive_ack(root,w,a,r)
        assert c.load(root/'status.json')['next_wave']==2;reject(lambda:c.intent(root,ass(),test=True));assert c.sha(base)==before
with tempfile.TemporaryDirectory() as td:
    t=P(td);root,base=setup(t)
    with c.locked(root):
        w,_=c.intent(root,ass(),test=True);ready(root,w)
        r=t/'hold';r.write_text('full hold synthetic')
        c.tombstone(root,w,dict(intent_sha=c.sha(c.wave_dir(root,w)/'intent.json'),status='ALL_RESERVED_AND_OBSERVED_HELD',path=str(r),sha=c.sha(r)))
        reject(lambda:c.intent(root,ass('b','b'),test=True));db=c.connect(root);assert c.count(db)==1;db.close()
print('PASS: prior/hold/reuse, missing start, group survivors, precommit rollback, postcommit recovery, idempotent reconcile, archive gate/recovery, immutable baseline, markerless tombstone. No real engine.')
