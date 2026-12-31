"""Private quarantine-only V6 checkpoint contract. No engine launcher."""
import contextlib, fcntl, hashlib, json, os, pathlib, shutil, sqlite3, time, zipfile
P=pathlib.Path
GIB=1024**3
def req(v,m):
    if not v: raise RuntimeError(m)
def enc(x): return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def durable(p,data,replace=False):
    p=P(p); tmp=p.with_name(p.name+'.tmp-'+str(os.getpid()))
    with tmp.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    if replace:os.replace(tmp,p)
    else:
        os.link(tmp,p);tmp.unlink()
    sync(p.parent)
def load(p):return json.loads(P(p).read_bytes())
def write(p,x,replace=False):durable(p,enc(x),replace)
def pin(p,s):
    p=P(p);req(p.is_file() and not p.is_symlink() and sha(p)==s,'pin mismatch '+str(p));return p
def free(root,needed=0,reserve=4*GIB):
    req(shutil.disk_usage(root).free>=reserve+needed,'insufficient disk reserve')
def proc_scope():
    return dict(boot=P('/proc/sys/kernel/random/boot_id').read_text().strip(),pidns=os.readlink('/proc/self/ns/pid'))
def identity(pid):
    try:
        f=P('/proc')/str(pid)/'stat'; s=f.read_text(); a=s[s.rindex(')')+2:].split()
        return dict(pid=int(pid),pgid=int(a[2]),start=int(a[19]),**proc_scope())
    except (FileNotFoundError,ProcessLookupError):return None
def group_empty(ident):
    # A different boot/namespace is NOT proof. Require same visible PID namespace.
    req(all(ident[k]==v for k,v in proc_scope().items()),'process scope not independently proven')
    req(ident['pid']==ident['pgid'] and ident['start']>0,'invalid group identity')
    # Two strict scans and killpg(0) existence check; never signal or kill.
    for _ in range(2):
        for p in P('/proc').iterdir():
            if p.name.isdigit():
                q=identity(int(p.name))
                if q and q['pgid']==ident['pgid']:return False
        try:os.killpg(ident['pgid'],0);return False
        except ProcessLookupError:pass
    return True
def count(db):return db.execute('select count(*) from seen').fetchone()[0]
def connect(root):
    db=sqlite3.connect(P(root)/'ledger.sqlite');db.execute('PRAGMA synchronous=FULL');db.execute('PRAGMA journal_mode=DELETE');return db
@contextlib.contextmanager
def locked(root):
    with (P(root)/'controller.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
def schema(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS v6_reserve(wave INT, source_gid TEXT UNIQUE, source_orbit TEXT UNIQUE, gid TEXT UNIQUE, seed TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS v6_waves(wave INT PRIMARY KEY,intent TEXT UNIQUE,marker TEXT,state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS v6_holds(key TEXT PRIMARY KEY,wave INT);
CREATE TABLE IF NOT EXISTS v6_archive(wave INT PRIMARY KEY, receipt TEXT NOT NULL);''')
def reserve_for(root,a,test):
    if test:
        req(a.get("synthetic_fixture") is True and P(root).resolve().is_relative_to(P("/tmp").resolve()),"synthetic-only low reserve")
        return 0
    req(not a.get("synthetic_fixture"),"synthetic ancestry cannot activate production")
    return 4*GIB
def init(root,ancestry,baseline,*,test=False):
    root=P(root); req(not root.exists(),'new root required')
    req(ancestry['scope']=='PARENT_INTERRUPTED_PREFIX_SNAPSHOT','wrong lineage')
    req(ancestry['controller_exit_verified'] is False,'do not invent exit')
    req(ancestry['old_process_exclusion_verified'] is True,'old process exclusion missing')
    # Caller must independently supply pinned proof of old process exclusion, not lock-only.
    for k in ('old_process_proof','prefix_proof','known_union','held_gids','archive_index','pool_receipt','used_sources'):
        pin(ancestry[k]['path'],ancestry[k]['sha'])
    baseline=pin(baseline,ancestry['baseline_sha'])
    reserve=reserve_for(root,ancestry,test)
    free(root.parent,baseline.stat().st_size+ancestry['wave_max_bytes'],reserve)
    root.mkdir();sync(root.parent)
    (root/'waves').mkdir();sync(root)
    with baseline.open('rb') as a,(root/'ledger.sqlite').open('xb') as b:
        shutil.copyfileobj(a,b);b.flush();os.fsync(b.fileno())
    req(sha(root/'ledger.sqlite')==ancestry['baseline_sha'],'copy mismatch')
    db=connect(root);req(db.execute('PRAGMA quick_check').fetchone()==('ok',) and count(db)==ancestry['baseline_count'],'baseline integrity/count')
    schema(db);db.commit();db.close()
    write(root/'ancestry.json',ancestry)
    write(root/'status.json',dict(state='READY',next_wave=1,count=ancestry['baseline_count'],ancestry_sha=sha(root/'ancestry.json')))
def wave_dir(root,w):return P(root)/'waves'/str(w)
def verify_ancestry(root):
    a=load(P(root)/'ancestry.json')
    for k in ('old_process_proof','prefix_proof','known_union','held_gids','archive_index','pool_receipt','used_sources'):
        pin(a[k]['path'],a[k]['sha'])
    return a
def intent(root,assignments,*,test=False):
    root=P(root);a=verify_ancestry(root);s=load(root/'status.json')
    req(s['ancestry_sha']==sha(root/'ancestry.json') and s['state']=='READY','not ready')
    free(root,a['wave_max_bytes'],reserve_for(root,a,test))
    w=s['next_wave'];d=wave_dir(root,w);req(not d.exists(),'existing intent; recover first')
    # used_sources file generated by root exhaustive prior/reserved union, explicit gid/orbit namespaces.
    prior=load(a['used_sources']['path']);pg=set(prior['gids']);po=set(prior['orbits'])
    h=set(P(a['held_gids']['path']).read_text().split())
    db=connect(root)
    try:
        req(count(db)==s['count'],'DB count changed')
        req(w==1 or db.execute('select 1 from v6_archive where wave=?',(w-1,)).fetchone(),'previous private archive missing')
        ids=set();seeds=set();sg=set();so=set()
        for x in assignments:
            req(set(x)=={'gid','seed','source_gid','source_orbit','budget','lane'},'assignment schema')
            req(x['budget'] in (10000,20000) and all(isinstance(x[k],str) and x[k] for k in ('gid','seed','source_gid','source_orbit')),'assignment identity')
            req(x['gid'].startswith(a['gid_prefix']) and x['seed'].startswith(a['seed_prefix']),'unreserved namespaces')
            req(x['gid'] not in ids and x['seed'] not in seeds and x['source_gid'] not in sg|pg|h and x['source_orbit'] not in so|po,'reserved or historical reuse')
            ids.add(x['gid']);seeds.add(x['seed']);sg.add(x['source_gid']);so.add(x['source_orbit'])
        req(assignments,'empty plan');d.mkdir();sync(d.parent)
        x=dict(scope='QUARANTINE_ONLY',wave=w,ancestry_sha=s['ancestry_sha'],before=s['count'],seconds=90,assignments=assignments)
        write(d/'intent.json',x);is_=sha(d/'intent.json')
        with db:
            for x in assignments:db.execute('insert into v6_reserve values(?,?,?,?,?)',(w,x['source_gid'],x['source_orbit'],x['gid'],x['seed']))
            db.execute('insert into v6_waves values(?,?,NULL,?)',(w,is_,'RESERVED'))
        write(root/'status.json',dict(s,state='RESERVED',intent_sha=is_),True)
        return w,is_
    finally:db.close()
def record_spawn(root,w,lane,ident):
    d=wave_dir(root,w);i=load(d/'intent.json');req(lane in {x['lane'] for x in i['assignments']},'unexpected lane')
    req(identity(ident['pid'])==ident and ident['pid']==ident['pgid'],'unverified identity')
    write(d/f'spawn-{lane}.json',dict(intent_sha=sha(d/'intent.json'),identity=ident))
def all_excluded(root,w):
    d=wave_dir(root,w); lanes={x['lane'] for x in load(d/'intent.json')['assignments']}
    for lane in lanes:
        f=d/f'spawn-{lane}.json'
        req(f.exists(),'missing launch receipt; independent process exclusion required')
        x=load(f);req(x['intent_sha']==sha(d/'intent.json') and group_empty(x['identity']),'survivor or wrong receipt')
    return True
def stage(root,w,files,rows,proof):
    # Called only by independent verifier adapter after legal replay, holdout and canonical checks.
    d=wave_dir(root,w);req(all_excluded(root,w),'workers not excluded')
    req(proof['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY' and proof['intent_sha']==sha(d/'intent.json'),'verifier status')
    pin(proof['receipt_path'],proof['receipt_sha'])
    p=d/'staged';req(not p.exists(),'stage exists');p.mkdir();sync(d)
    m={}
    for name,src in files.items():
        req(P(name).name==name and name.endswith('.btd'),'unsafe file')
        src=P(src);dest=p/name
        with src.open('rb') as x,dest.open('xb') as y:shutil.copyfileobj(x,y);y.flush();os.fsync(y.fileno())
        req(dest.stat().st_size%32==0,'bad BTD size')
        m[name]=dict(sha=sha(dest),rows=dest.stat().st_size//32)
    req(sum(x['rows'] for x in m.values())==len(rows),'count mismatch')
    # rows: exact canonical bytes in hex, independently derived one-per-BTD record
    req(len(set(rows))==len(rows),'within wave duplicate')
    write(p/'rows.json',rows)
    write(p/'manifest.json',dict(intent_sha=sha(d/'intent.json'),files=m,rows_sha=sha(p/'rows.json'),proof=proof));sync(p)
def verify_stage(d,p):
    m=load(p/'manifest.json');req(m['intent_sha']==sha(d/'intent.json'),'stage intent mismatch')
    pin(m['proof']['receipt_path'],m['proof']['receipt_sha']);pin(p/'rows.json',m['rows_sha'])
    for n,f in m['files'].items():req(pin(p/n,f['sha']).stat().st_size==32*f['rows'],'BTD mismatch')
    rows=load(p/'rows.json');req(len(rows)==sum(f['rows'] for f in m['files'].values()) and len(set(rows))==len(rows),'row conservation')
    return m,rows
def commit(root,w,*,crash=None):
    root=P(root);d=wave_dir(root,w);p=d/'staged';req(all_excluded(root,w),'workers alive')
    m,rows=verify_stage(d,p);i=load(d/'intent.json');marker=sha(p/'manifest.json');db=connect(root)
    try:
        req(db.execute('select intent,state from v6_waves where wave=?',(w,)).fetchone()==(sha(d/'intent.json'),'RESERVED'),'not reserved')
        req(count(db)==i['before'],'baseline changed')
        with db:
            for k in rows:db.execute('insert into seen values(?)',(bytes.fromhex(k),))
            req(count(db)==i['before']+len(rows),'admission count')
            db.execute("update v6_waves set marker=?,state='COMMITTED' where wave=?",(marker,w))
            if crash=='precommit':raise RuntimeError('synthetic precommit crash')
        if crash=='postcommit':raise RuntimeError('synthetic postcommit crash')
    finally:db.close()
    reconcile(root,w)
def reconcile(root,w):
    root=P(root);d=wave_dir(root,w);db=connect(root)
    try:
        row=db.execute('select intent,marker,state from v6_waves where wave=?',(w,)).fetchone()
        req(row and row[0]==sha(d/'intent.json'),'missing reservation; hold all, do not restart')
        req(row[2]=='COMMITTED' and row[1],'markerless/ambiguous wave; hold all')
        req(all_excluded(root,w),'live process')
        stagep=d/'staged';final=d/'verified'
        req(stagep.exists()!=final.exists(),'missing or duplicate publication')
        p=stagep if stagep.exists() else final;m,rows=verify_stage(d,p)
        req(sha(p/'manifest.json')==row[1],'marker mismatch')
        req(count(db)==load(d/'intent.json')['before']+len(rows),'DB marker mismatch')
        for k in rows:req(db.execute('select 1 from seen where k=?',(bytes.fromhex(k),)).fetchone(),'missing admitted key')
        if p==stagep:stagep.rename(final);sync(d)
        write(root/'status.json',dict(state='AWAIT_ARCHIVE',next_wave=w,count=count(db),ancestry_sha=sha(root/'ancestry.json'),marker=row[1]),True)
    finally:db.close()
def archive_ack(root,w,archive,receipt):
    root=P(root);d=wave_dir(root,w);s=load(root/'status.json')
    req(s['state']=='AWAIT_ARCHIVE' and s['next_wave']==w,'not awaiting archive')
    req(receipt['owner_only'] is True and receipt['local_sha']==sha(archive) and receipt['bytes']==P(archive).stat().st_size and receipt['marker']==s['marker'] and receipt['library_id'],'archive receipt mismatch')
    # Verify exact published contents; external caller still verifies complete raw evidence
    # and actual fresh owner-only metadata before setting owner_only.
    p=d/'verified'; expected={str(f.relative_to(d)):sha(f) for f in p.iterdir() if f.is_file()};expected['intent.json']=sha(d/'intent.json')
    with zipfile.ZipFile(archive) as z:
        ns=z.namelist();req(len(ns)==len(set(ns)) and z.testzip() is None,'invalid archive')
        for name,h in expected.items():
            req(name in ns,'missing archive member')
            with z.open(name) as f:req(hashlib.file_digest(f,'sha256').hexdigest()==h,'archive member mismatch')
    write(d/'archive-ack.json',receipt)
    resume_archive(root,w)
def resume_archive(root,w):
    """Idempotent recovery between owner-only receipt persistence, DB and status."""
    root=P(root);d=wave_dir(root,w);s=load(root/'status.json')
    req(s['state']=='AWAIT_ARCHIVE' and s['next_wave']==w,'not awaiting archive')
    p=d/'archive-ack.json';r=load(p)
    req(r['marker']==s['marker'] and r['owner_only'] is True and r['library_id'],'archive proof')
    db=connect(root)
    try:
        req(count(db)==s['count'],'count changed')
        old=db.execute('select receipt from v6_archive where wave=?',(w,)).fetchone()
        req(old is None or old==(sha(p),),'archive marker conflict')
        if old is None:
            with db:db.execute('insert into v6_archive values(?,?)',(w,sha(p)))
        write(root/'status.json',dict(state='READY',next_wave=w+1,count=s['count'],ancestry_sha=s['ancestry_sha']),True)
    finally:db.close()
def tombstone(root,w,hold_receipt):
    """Markerless interruption: preserve all reservations and stage, no admission.
    Root must verify complete raw preservation and canonical observed path/GID holds.
    New lineage required; cannot start more work under stale union.
    """
    root=P(root);d=wave_dir(root,w);i=load(d/'intent.json')
    req(all_excluded(root,w),'no process exclusion')
    req(hold_receipt['intent_sha']==sha(d/'intent.json') and hold_receipt['status']=='ALL_RESERVED_AND_OBSERVED_HELD','bad hold receipt')
    pin(hold_receipt['path'],hold_receipt['sha'])
    db=connect(root)
    try:
        row=db.execute('select intent,marker,state from v6_waves where wave=?',(w,)).fetchone()
        req(row==(sha(d/'intent.json'),None,'RESERVED') and count(db)==i['before'],'marker/count ambiguity')
        write(d/'tombstone.json',hold_receipt)
        with db:db.execute("update v6_waves set state='HELD' where wave=?",(w,))
        write(root/'status.json',dict(state='HELD_NEW_LINEAGE_REQUIRED',next_wave=w,count=count(db),ancestry_sha=sha(root/'ancestry.json'),tombstone_sha=sha(d/'tombstone.json')),True)
    finally:db.close()
