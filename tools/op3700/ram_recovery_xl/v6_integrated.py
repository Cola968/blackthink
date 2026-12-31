"""Code-only V6 integrated overlay transactions and worker barrier.
Caller must run under exclusive new-lineage lock; never use legacy root."""
import hashlib,json,os,pathlib,sqlite3,subprocess,sys,zipfile,collections
import v6_checkpoint as c
from v6_overlay import ro_baseline,create_overlay,btd_keys
P=pathlib.Path
def load(p):return c.load(p)
def verify_root(root):
    root=P(root);a=c.verify_ancestry(root);s=load(root/'status.json')
    c.req(s['ancestry_sha']==c.sha(root/'ancestry.json'),'ancestry mismatch')
    c.pin(a['baseline_path'],a['baseline_sha']);c.pin(a['namespace_proof']['path'],a['namespace_proof']['sha']);return a,s
def conn(root):
    a,s=verify_root(root)
    db=sqlite3.connect(P(root)/'overlay.sqlite',uri=True)
    db.execute('pragma synchronous=FULL');db.execute('pragma journal_mode=DELETE')
    ro_baseline(db,a['baseline_path'],a['baseline_sha'],a['baseline_count']);return db
def total(db,a):return a['baseline_count']+db.execute('select count(*) from seen').fetchone()[0]
def init(root,ancestry,*,test=False):
    root=P(root);c.req(not root.exists(),'new root required')
    c.req(ancestry['scope']=='PARENT_INTERRUPTED_PREFIX_SNAPSHOT' and ancestry['controller_exit_verified'] is False and ancestry['old_process_exclusion_verified'] is True,'ancestry/exclusion')
    for k in ('old_process_proof','prefix_proof','known_union','held_gids','archive_index','pool_receipt','used_sources','namespace_proof'):
        c.pin(ancestry[k]['path'],ancestry[k]['sha'])
    c.free(root.parent,ancestry['wave_max_bytes'],c.reserve_for(root,ancestry,test))
    root.mkdir();c.sync(root.parent);(root/'waves').mkdir();c.sync(root)
    db=sqlite3.connect(root/'overlay.sqlite',uri=True)
    try:
        db.execute('pragma synchronous=FULL');db.execute('pragma journal_mode=DELETE')
        ro_baseline(db,ancestry['baseline_path'],ancestry['baseline_sha'],ancestry['baseline_count'])
        create_overlay(db)
        db.executescript('''CREATE TABLE reserved(wave INT,source_gid INTEGER UNIQUE,source_orbit TEXT UNIQUE,gid INTEGER UNIQUE,seed TEXT UNIQUE,lane INT,budget INT);
CREATE TABLE actual_waves(wave INT PRIMARY KEY,plan_sha TEXT UNIQUE,intent_sha TEXT UNIQUE,marker TEXT,state TEXT NOT NULL);
CREATE TABLE archived(wave INT PRIMARY KEY,receipt_sha TEXT);
CREATE TABLE held_wave(wave INT PRIMARY KEY,receipt_sha TEXT);''')
        db.commit()
    finally:db.close()
    c.write(root/'ancestry.json',ancestry)
    c.write(root/'status.json',dict(state='READY',next_wave=1,count=ancestry['baseline_count'],ancestry_sha=c.sha(root/'ancestry.json')))
def reserve_plan(root,plan,*,test=False):
    """Plan exact V5 shape (validated separately by reserve_v5). Global disjoint source usage."""
    root=P(root);a,s=verify_root(root)
    c.req(s['state']=='READY' and plan['wave']==s['next_wave'] and plan['scope']=='QUARANTINE_ONLY' and 0<plan['seconds']<=120,'scope/wave')
    c.free(root,a['wave_max_bytes'],c.reserve_for(root,a,test))
    w=plan['wave'];d=c.wave_dir(root,w);c.req(not d.exists(),'existing wave')
    prior=load(a['used_sources']['path']);pg={int(g) for g in prior['gids']};po=set(prior['orbits'])
    held={int(g) for g in P(a['held_gids']['path']).read_text().split()}
    db=conn(root)
    try:
        c.req(total(db,a)==s['count'],'overlay count mismatch')
        c.req(w==1 or db.execute('select 1 from archived where wave=?',(w-1,)).fetchone(),'previous private archive missing')
        gs=set();ss=set();srcs=set();orbs=set();lanes=set();cpus=set();res=[]
        for x in plan['assignments']:
            lane=x['lane'];cpu=x['cpu'];b=x['budget']
            c.req(lane not in lanes and cpu not in cpus and b in (10000,20000) and x['sources'],'lane/budget')
            lanes.add(lane);cpus.add(cpu)
            for i,z in enumerate(x['sources']):
                sg=int(z['gid']);o=z['orbit'];gid=x['game_id_base']+i;seed=x['seed_base']+i
                c.req(0<=gid<2**32 and a['gid_min']<=gid<a['gid_max'] and gid>>28==a['gid_nibble'] and a['gid_nibble']!=12,'GID namespace')
                c.req(a['seed_min']<=seed<a['seed_max'],'seed namespace')
                c.req(len(bytes.fromhex(o))==25,'source orbit encoding')
                c.req(gid not in gs|held and seed not in ss and sg not in srcs|pg|held and o not in orbs|po,'reserved/held/historical identity reuse')
                c.req(not db.execute('select 1 from prior.games where gid=? or seed=?',(gid,str(seed))).fetchone(),'prior generated GID/seed')
                c.req(not db.execute('select 1 from games where gid=? or seed=?',(gid,str(seed))).fetchone(),'overlay generated GID/seed')
                gs.add(gid);ss.add(seed);srcs.add(sg);orbs.add(o);res.append((w,sg,o,gid,str(seed),lane,b))
        c.req(res,'empty reservation');d.mkdir();c.sync(d.parent)
        pp=d/'source-plan.json';c.write(pp,plan);ps=c.sha(pp)
        i=dict(wave=w,plan_sha=ps,ancestry_sha=s['ancestry_sha'],before=s['count'],assignments=plan['assignments'])
        c.write(d/'intent.json',i);is_=c.sha(d/'intent.json')
        with db:
            db.executemany('insert into reserved values(?,?,?,?,?,?,?)',res)
            db.execute("insert into actual_waves values (?,?,?,NULL,'RESERVED')",(w,ps,is_))
        c.write(root/'status.json',dict(s,state='RESERVED',intent_sha=is_),True)
        return w,ps
    finally:db.close()
def reserve_v5(root,plan,gate_path,gate_sha):
    # Existing immutable worker/gate/pool: validation is required before durable reservation.
    from mid_v5_common import pool,binding,assignment_check,source
    from gate_v2 import gate_load
    cfg,checked=gate_load(gate_path,gate_sha,'QUARANTINE_ONLY')
    a,s=verify_root(root)
    c.req(plan['gate_sha']==gate_sha and cfg['known_all_digests']['sha256']==a['known_union']['sha'],'V5 gate holdout mismatch')
    r,rows,mb=pool()
    c.req(mb['pool_receipt_sha']==a['pool_receipt']['sha'] and plan['binding']==binding(a['known_union']['sha']) and r['engine_sha']==cfg['engine']['sha256'] and r['net_sha']==cfg['network']['sha256'],'V5 source/teacher binding')
    assignment_check(plan,rows)
    return reserve_plan(root,plan)
def spawn_barrier(root,w,lane,cmd,log,*,test=False,fail_before_receipt=False,fail_before_grant=False):
    """Worker blocked by pipe until both durable V5 and V6 spawn receipts exist.
    Missing/partial receipt always blocks automatic recovery, even when EOF prevented exec."""
    root=P(root);a,s=verify_root(root);d=c.wave_dir(root,w)
    c.req(s['state']=='RESERVED' and s['next_wave']==w,'not reserved')
    c.free(root,a['wave_max_bytes'],c.reserve_for(root,a,test))
    pp=d/'source-plan.json';plan=load(pp);ps=c.sha(pp)
    c.req(lane in {x['lane'] for x in plan['assignments']} and os.path.isabs(cmd[0]),'lane/command')
    if not test:
        c.req(a['v5_worker_sha'] and c.sha(a['v5_worker_path'])==a['v5_worker_sha'],'V5 worker binary identity')
        ass=next(x for x in plan['assignments'] if x['lane']==lane)
        expected=[a['taskset_path'],'-c',str(ass['cpu']),a['timeout_path'],'--kill-after=10s',str(plan['seconds']+30)+'s',a['python_path'],'-B',a['v5_worker_path'],'--gate',a['gate_path'],'--gate-sha',plan['gate_sha'],'--plan',str(pp),'--plan-sha',ps,'--run-dir',str(d/f'worker-{lane}'),'--lane',str(lane)]
        c.req(cmd==expected,'unexpected worker command')
    ip=d/f'spawn-intent-{lane}.json';rp=d/f'spawn-receipt-{lane}.json'
    granted=False
    c.write(ip,dict(lane=lane,plan_sha=ps,cmd=cmd,start_new_session=True));read,write=os.pipe()
    try:
        proc=subprocess.Popen([sys.executable,'-B',str(P(__file__).with_name('v6_barrier.py')),str(read),*cmd],pass_fds=(read,),start_new_session=True,stdout=log,stderr=subprocess.STDOUT)
        os.close(read);read=-1
        if fail_before_receipt:raise RuntimeError('synthetic crash before receipt')
        ident=c.identity(proc.pid);c.req(ident is not None and ident['pid']==ident['pgid'],'barrier group identity')
        v5=dict(pid=ident['pid'],pgid=ident['pgid'],start_ticks=ident['start'])
        c.write(rp,dict(lane=lane,plan_sha=ps,intent_sha=c.sha(ip),identity=v5))
        c.record_spawn(root,w,lane,ident)
        if fail_before_grant:raise RuntimeError('synthetic crash before grant')
        c.write(d/f'grant-{lane}.json',dict(intent_sha=c.sha(d/'intent.json'),v5_receipt_sha=c.sha(rp),v6_identity=ident))
        os.write(write,b'G');granted=True
        return proc,dict(lane=lane,identity=v5,cmd=cmd,intent_sha=c.sha(ip),spawn_receipt_sha=c.sha(rp))
    finally:
        if read>=0:os.close(read)
        os.close(write)
        if 'proc' in locals() and not granted:proc.wait(timeout=10)
def _check_stage(root,w):
    a,s=verify_root(root);d=c.wave_dir(root,w);p=d/'staged' if (d/'staged').exists() else d/'verified'
    c.req((d/'staged').exists()!=(d/'verified').exists(),'ambiguous stage')
    m=load(p/'manifest.json')
    c.req(m['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY' and m['builder_sha']==c.sha(__file__),'manifest status/builder')
    c.req(m['intent_sha']==c.sha(d/'intent.json') and m['plan_sha']==c.sha(d/'source-plan.json'),'stage binding')
    for n,h in m['file_sha'].items():c.req(P(n).name==n and c.pin(p/n,h).is_file(),'file proof')
    names={x['path'] for x in m['raw_proof']}
    c.req(len(names)==len(m['raw_proof']) and {'intent.json','source-plan.json'}<=names,'raw inventory')
    if not a.get('synthetic_fixture'):
        mandatory={'workers-started.json','workers-ended.json'}
        for lane in {x['lane'] for x in load(d/'source-plan.json')['assignments']}:
            mandatory.update(f'{n}-{lane}.json' for n in ('spawn','spawn-intent','spawn-receipt','grant'))
            mandatory.update([f'worker-{lane}/{n}' for n in ('receipt.json','starts.jsonl','attempts.jsonl','all-trajectories.jsonl')]+[f'worker-{lane}.log'])
        c.req(mandatory<=names,'worker proof coverage')
    for item in m['raw_proof']:
        rel=P(item['path']);c.req(not rel.is_absolute() and '..' not in rel.parts and (d/rel).resolve().is_relative_to(d.resolve()),'raw path escape');c.pin(d/rel,item['sha'])
    return a,s,d,p,m
def commit_stage(root,w,*,crash=None):
    """ONE transaction: exact physical BTD keys + ALL attempted GIDs/seeds + V6 wave marker."""
    import numpy as np
    a,s,d,p,m=_check_stage(root,w);c.req(s['state']=='RESERVED' and p.name=='staged' and c.all_excluded(root,w),'not ready for admission')
    known=np.memmap(c.pin(a['known_union']['path'],a['known_union']['sha']),dtype='<u8',mode='r')
    c.req(len(known)>0 and (known[1:]>known[:-1]).all(),'known digest order')
    held={int(g) for g in P(a['held_gids']['path']).read_text().split()}
    marker=c.sha(p/'manifest.json');db=conn(root)
    try:
        c.req(db.execute('select plan_sha,intent_sha,marker,state from actual_waves where wave=?',(w,)).fetchone()==(m['plan_sha'],m['intent_sha'],None,'RESERVED'),'marker exists or intent mismatch')
        c.req(total(db,a)==load(d/'intent.json')['before']==s['count'],'precommit count')
        reserved={g:(seed,sg,o) for g,seed,sg,o in db.execute('select gid,seed,source_gid,source_orbit from reserved where wave=?',(w,))}
        attempts={int(x['gid']):x for x in m['attempts']};c.req(len(attempts)==len(m['attempts']),'duplicate attempted GID')
        with db:
            for g,x in attempts.items():
                c.req(g in reserved and (str(x['seed']),x['source_gid'],x['source_orbit'])==reserved[g] and g not in held,'attempt mismatch')
                c.req(x['reason'] in ('NATURAL_ELIGIBLE','HELD_AMBIGUOUS','UNRESOLVED_REJECT'),'invalid attempt policy')
                c.req(not db.execute('select 1 from prior.games where gid=? or seed=?',(g,str(x['seed']))).fetchone(),'prior identity reuse')
                db.execute('insert into games values (?,?)',(g,str(x['seed'])))
            eligible={g for g,x in attempts.items() if x['reason']=='NATURAL_ELIGIBLE'}
            n=0
            for name in sorted(m['btd_files']):
                for key,g in btd_keys(c.pin(p/name,m['file_sha'][name]),known,held,eligible):
                    c.req(not db.execute('select 1 from prior.seen where k=?',(key,)).fetchone(),'prior key duplicate')
                    db.execute('insert into seen values(?)',(key,));n+=1
            c.req(n==m['rows'] and total(db,a)==s['count']+n,'row count')
            db.execute("update actual_waves set marker=?,state='COMMITTED' where wave=?",(marker,w))
            if crash=='precommit':raise RuntimeError('synthetic precommit crash')
        if crash=='postcommit':raise RuntimeError('synthetic postcommit crash')
    finally:db.close()
    reconcile(root,w)
def reconcile(root,w):
    a,s,d,p,m=_check_stage(root,w)
    c.req(c.all_excluded(root,w),'group not empty')
    db=conn(root)
    try:
        marker=c.sha(p/'manifest.json');before=load(d/'intent.json')['before']
        c.req(db.execute('select plan_sha,intent_sha,marker,state from actual_waves where wave=?',(w,)).fetchone()==(m['plan_sha'],m['intent_sha'],marker,'COMMITTED'),'marker missing/mismatch')
        c.req(total(db,a)==before+m['rows'],'committed count mismatch')
        import numpy as np
        known=np.memmap(a['known_union']['path'],dtype='<u8',mode='r');held={int(g) for g in P(a['held_gids']['path']).read_text().split()}
        ats={int(x['gid']):x for x in m['attempts']};eligible={g for g,x in ats.items() if x['reason']=='NATURAL_ELIGIBLE'}
        for g,x in ats.items():c.req(db.execute('select seed from games where gid=?',(g,)).fetchone()==(str(x['seed']),),'attempt missing')
        for n in m['btd_files']:
            for key,g in btd_keys(p/n,known,held,eligible):c.req(db.execute('select 1 from seen where k=?',(key,)).fetchone(),'admitted key absent')
        if p.name=='staged':p.rename(d/'verified');c.sync(d)
        c.write(P(root)/'status.json',dict(state='AWAIT_ARCHIVE',next_wave=w,count=total(db,a),ancestry_sha=s['ancestry_sha'],marker=marker),True)
    finally:db.close()
def verify_v5_stage(root,w,gate_path,gate_sha):
    """Reuse exact V5 worker contract + claimsafe independent full legal replay.
    Parent verifies this adapter separately; no imported engine code. Only called for new lineage."""
    import chess,numpy as np
    from gate_v2 import gate_load
    from mid_v5_common import pool,binding,source,identity,prefix_source,assignment_check,journals,spawn_inventory
    from verify_claimsafe import verify
    from verify_night_selfplay import game_rows
    from produce_night_selfplay import digest_hit
    root=P(root);a,s=verify_root(root);d=c.wave_dir(root,w);pp=d/'source-plan.json';plan=load(pp);ps=c.sha(pp)
    c.req(s['state']=='RESERVED' and c.all_excluded(root,w),'unverified exit')
    cfg,checked=gate_load(gate_path,gate_sha,'QUARANTINE_ONLY');r,rows,mb=pool()
    c.req(plan['gate_sha']==gate_sha and cfg['known_all_digests']['sha256']==a['known_union']['sha'] and mb['pool_receipt_sha']==a['pool_receipt']['sha'] and plan['binding']==binding(a['known_union']['sha']),'gate/pool binding')
    c.req(r['engine_sha']==cfg['engine']['sha256'] and r['net_sha']==cfg['network']['sha256'],'teacher identity')
    assignment_check(plan,rows);dig=np.memmap(checked('known_all_digests'),dtype='<u8',mode='r')
    c.req(len(dig)>0 and (dig[1:]>dig[:-1]).all(),'digest sort')
    ids=spawn_inventory(plan,d,load(d/'workers-started.json'),load(d/'workers-ended.json'))
    file_list=['source-plan.json','intent.json','workers-started.json','workers-ended.json']
    for lane in ids:file_list.extend(f'{n}-{lane}.json' for n in ('spawn','spawn-intent','spawn-receipt','grant'))
    db=conn(root);p=d/'staged';c.req(not p.exists(),'stage exists');p.mkdir();c.sync(d)
    fds={};ret=set();attempts=[];counts=collections.Counter();stats=collections.Counter()
    try:
        for ass in plan['assignments']:
            lane=ass['lane'];q=d/f'worker-{lane}';r=load(q/'receipt.json')
            c.req(r['schema']=='RAM72_CLAIMSAFE_WORKER_MIDV5' and r['scope']=='QUARANTINE_ONLY' and r['status']=='PRODUCED_CLAIMSAFE_MIDV5' and r['plan_sha']==ps and r['gate_sha256']==gate_sha and r['lane']==lane and r['engine_context_closed'] is True and r['engine_pgid']==ids[lane]['pgid'] and r['engine_pid']>0 and r['engine_start_ticks']>0 and type(r['engine_returncode']) is int and r['engine_returncode']==0,'worker identity')
            c.req(r['sources']==cfg['sources'] and r['source_sha256']==a['v5_worker_sha'] and r['mid_binding']==mb and r['budget']==ass['budget'] and r['game_id_base']==ass['game_id_base'] and r['seed_base']==ass['seed_base'],'worker source')
            file_list.extend([f'worker-{lane}/receipt.json',f'worker-{lane}.log'])
            for n,k in [('starts.jsonl','starts_sha256'),('attempts.jsonl','attempts_sha256'),('all-trajectories.jsonl','ledger_sha256')]:
                c.pin(q/n,r[k]);file_list.append(f'worker-{lane}/{n}')
            starts=[json.loads(l) for l in (q/'starts.jsonl').open()];ats=[json.loads(l) for l in (q/'attempts.jsonl').open()]
            journals(ass,starts,ats,ps,rows)
            c.req(len(ats)==r['attempts'] and sum(x['nodes'] for x in ats)==r['native_nodes'],'attempt conservation')
            worker=collections.Counter();n=0
            for line in (q/'all-trajectories.jsonl').open():
                c.req(n<len(ats),'extra trajectory')
                g=json.loads(line);at=ats[n];z=source(ass,n,rows)
                c.req(g['game_id']==at['gid'] and g['seed']==at['seed'] and g['source_assignment']==starts[n] and g['budget']==ass['budget'] and g['prefix']==z['prefix'] and g['prefix_source']==prefix_source(z) and at['nodes']==g['native_nodes'] and at['reason']==g['eligibility'],'trajectory assignment')
                attempts.append(dict(gid=at['gid'],seed=at['seed'],source_gid=at['source'][0],source_orbit=at['source'][1],reason=at['reason']))
                v=verify(g,scope='QUARANTINE_ONLY');worker[at['reason']]+=1;worker['raw_candidates']+=v['raw_candidates'];worker['admitted_candidates']+=v['admitted_candidates']
                worker['protected_rejected']+=sum(x['protected_rejected'] for x in g['search']);worker['misaligned']+=sum(not x['aligned'] for x in g['search'])
                b=chess.Board()
                for u in g['prefix']:
                    b.push_uci(u)
                    if b.ply()>=12:c.req(not digest_hit(b,dig),'protected prefix')
                for move in g['search']:
                    if move['sel']:c.req(not digest_hit(b,dig),'protected selected key')
                    if move['protected_rejected']:c.req(digest_hit(b,dig),'false hold flag')
                    b.push_uci(move['uci'])
                if v['status']=='NATURAL_ELIGIBLE':
                    budget,gid,seed,split,data,_,_=game_rows(g)
                    for key,_,rec,phase in data:
                        if key in ret or db.execute('select 1 from prior.seen where k=?',(key,)).fetchone() or db.execute('select 1 from seen where k=?',(key,)).fetchone():
                            stats['dedup']+=1;continue
                        name=f'QUARANTINE-{split}-n{budget}-{phase}.btd'
                        if name not in fds:fds[name]=(p/name).open('xb')
                        fds[name].write(rec);counts[name]+=1;ret.add(key)
                n+=1
            c.req(n==len(ats) and dict(+worker)=={k:n for k,n in r['counts'].items() if n},'worker counts')
            stats.update(worker)
        c.req(sum(counts.values())==stats['admitted_candidates']-stats['dedup'],'row conservation')
        for f in fds.values():f.flush();os.fsync(f.fileno());f.close()
        # Live group proof rechecked by commit; all raw inputs are SHA pinned.
        manifest=dict(status='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY',builder_sha=c.sha(__file__),intent_sha=c.sha(d/'intent.json'),plan_sha=ps,attempts=attempts,rows=sum(counts.values()),stats=dict(stats),btd_files=sorted(counts),file_sha={n:c.sha(p/n) for n in counts},raw_proof=[dict(path=n,sha=c.sha(d/n)) for n in sorted(set(file_list))])
        c.write(p/'manifest.json',manifest);c.sync(p)
        return manifest
    finally:
        for f in fds.values():
            if not f.closed:f.close()
        db.close()
def build_archive(root,w,out):
    a,s,d,p,m=_check_stage(root,w);c.req(p.name=='verified' and s['state']=='AWAIT_ARCHIVE' and s['marker']==c.sha(p/'manifest.json'),'archive state')
    files={str((p/n).relative_to(d)):h for n,h in m['file_sha'].items()}
    files['verified/manifest.json']=s['marker']
    files.update({r['path']:r['sha'] for r in m['raw_proof']})
    c.req({'intent.json','source-plan.json'}<=files.keys(),'missing ancestry')
    with zipfile.ZipFile(out,'x',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for n,h in files.items():z.write(c.pin(d/n,h),n)
        z.writestr('archive-manifest.json',c.enc(dict(scope='QUARANTINE_ONLY',marker=s['marker'],files=files)))
    with open(out,'rb') as f:os.fsync(f.fileno())
    c.sync(P(out).parent);verify_archive(root,w,out)
    return dict(local_sha=c.sha(out),bytes=P(out).stat().st_size,marker=s['marker'])
def verify_archive(root,w,out):
    a,s,d,p,m=_check_stage(root,w);c.req(p.name=='verified','unverified archive')
    expected={f'verified/{n}':h for n,h in m['file_sha'].items()};expected['verified/manifest.json']=c.sha(p/'manifest.json');expected.update({x['path']:x['sha'] for x in m['raw_proof']})
    with zipfile.ZipFile(out) as z:
        ns=z.namelist();c.req(len(ns)==len(set(ns)) and set(ns)==set(expected)|{'archive-manifest.json'} and z.testzip() is None,'archive coverage')
        c.req(json.loads(z.read('archive-manifest.json'))==dict(scope='QUARANTINE_ONLY',marker=c.sha(p/'manifest.json'),files=expected),'archive manifest')
        for n,h in expected.items():
            with z.open(n) as f:c.req(hashlib.file_digest(f,'sha256').hexdigest()==h,'archive hash')
def acknowledge_archive(root,w,out,receipt,*,crash=None):
    """External owner-only Library metadata verification REQUIRED before call."""
    a,s,d,p,m=_check_stage(root,w);c.req(s['state']=='AWAIT_ARCHIVE' and s['next_wave']==w,'archive state')
    c.req(receipt['owner_only'] is True and receipt['library_id'] and receipt['local_sha']==c.sha(out) and receipt['bytes']==P(out).stat().st_size and receipt['marker']==s['marker'],'remote proof')
    verify_archive(root,w,out)
    c.write(d/'archive-ack.json',receipt)
    if crash=='receipt':raise RuntimeError('synthetic receipt crash')
    resume_archive(root,w)
def resume_archive(root,w):
    a,s,d,p,m=_check_stage(root,w);c.req(s['state']=='AWAIT_ARCHIVE' and s['next_wave']==w,'archive state')
    q=d/'archive-ack.json';r=load(q)
    c.req(r['owner_only'] is True and r['library_id'] and r['marker']==s['marker'],'archive receipt')
    db=conn(root)
    try:
        rh=c.sha(q);old=db.execute('select receipt_sha from archived where wave=?',(w,)).fetchone()
        c.req(old is None or old==(rh,),'conflicting archive marker')
        if old is None:
            with db:db.execute('insert into archived values(?,?)',(w,rh))
        c.write(P(root)/'status.json',dict(state='READY',next_wave=w+1,count=s['count'],ancestry_sha=s['ancestry_sha']),True)
    finally:db.close()

def run_v5_workers(root,w,lease_path,lease_sha):
    """Bounded real worker orchestration; requires actual authorized reserve_v5 and lease.
    Not invoked in synthetic tests; root must independently smoke before use."""
    root=P(root);a,s=verify_root(root);d=c.wave_dir(root,w);pp=d/'source-plan.json';plan=load(pp);ps=c.sha(pp)
    c.req(s['state']=='RESERVED' and not a.get('synthetic_fixture'),'actual reserve required')
    c.req(a['gate_sha']==plan['gate_sha'] and c.sha(a['gate_path'])==a['gate_sha'],'gate identity')
    c.pin(lease_path,lease_sha);c.req(plan['lease_sha']==lease_sha,'lease/plan mismatch')
    import datetime,time
    lease=load(lease_path);now=time.time()
    c.req(lease['status']=='ROOT_GRANT_V6_QUARANTINE_ONLY_NO_TRAINING' and lease['ancestry_sha']==s['ancestry_sha'] and lease['gate_sha']==plan['gate_sha'],'lease scope')
    c.req(datetime.datetime.fromisoformat(lease['stop_utc']).timestamp()>now+plan['seconds']+45,'deadline')
    c.req({x['cpu'] for x in plan['assignments']}<=set(lease['worker_cpus'])<=set(os.sched_getaffinity(0)),'CPU allocation')
    c.free(root,a['wave_max_bytes'])
    jobs=[];records=[];logs=[];failed=False
    try:
        for x in plan['assignments']:
            lane=x['lane'];f=(d/f'worker-{lane}.log').open('xb');logs.append(f)
            cmd=[a['taskset_path'],'-c',str(x['cpu']),a['timeout_path'],'--kill-after=10s',str(plan['seconds']+30)+'s',a['python_path'],'-B',a['v5_worker_path'],'--gate',a['gate_path'],'--gate-sha',plan['gate_sha'],'--plan',str(pp),'--plan-sha',ps,'--run-dir',str(d/f'worker-{lane}'),'--lane',str(lane)]
            proc,rec=spawn_barrier(root,w,lane,cmd,f);jobs.append((lane,proc));records.append(rec)
        c.write(d/'workers-started.json',dict(workers=records))
    except BaseException:
        failed=True
        raise
    finally:
        results=[]
        for lane,proc in jobs:
            code=proc.wait()
            f=d/f'spawn-{lane}.json';ident=load(f)['identity'];empty=c.group_empty(ident)
            v5=next(x['identity'] for x in records if x['lane']==lane)
            results.append(dict(lane=lane,identity=v5,exit=code,group_survivors=[] if empty else [ident['pgid']]))
        for f in logs:f.flush();os.fsync(f.fileno());f.close()
        c.write(d/'workers-ended.json',dict(results=results,launch_failed=failed,all_worker_groups_empty=all(not x['group_survivors'] for x in results)))
    c.req(len(jobs)==len(plan['assignments']) and all(x['exit']==0 and not x['group_survivors'] for x in results),'worker error; full reservations held')
