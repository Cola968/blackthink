#!/usr/bin/env python3
"""Resume-safe native selfplay campaign, staged up to 100M UNIQUE train rows.
Runs only on explicit request. Raw blocks and QC packs are quarantine artifacts.
No implicit training, release, or Lichess deployment.
"""
import argparse, concurrent.futures, hashlib, json, os, re, shutil, subprocess, tempfile, time
from pathlib import Path
import numpy as np
from n6_btd_exact_dedup import audit, ROW, KEY, FIELDS, sha

REASONS={'checkmate','stalemate','insufficient','75','50','50claim','threefold','threefold-next','ply-limit'}
STAGES=(3_000_000,5_000_000,10_000_000,25_000_000,50_000_000,100_000_000)
BITS=np.array([i.bit_count() for i in range(256)],dtype=np.uint8)
BLOCK=re.compile(r'chunk-(\d{9})$')
FIXED_PROFILES=('warm40','fixed-low')

def node_budget(a):
    """Keep legacy campaign receipts identical; low-budget runs must use a new root."""
    nodes=getattr(a,'nodes',40000)
    if a.profile=='fixed-low':
        if not 2000<=nodes<=8000 or a.deep_percent!=0:
            raise ValueError('fixed-low needs 2000-8000 nodes and no deep sampling')
    elif nodes!=40000:
        raise ValueError('non-40k node budgets require the explicit fixed-low profile')
    return nodes

def save(path,data):
    with path.open('x',encoding='utf-8') as f:
        json.dump(data,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())

def publish(src,dest):
    for i in range(10):
        if dest.exists():raise FileExistsError(dest)
        try:src.rename(dest);return
        except PermissionError:
            if i==9:raise
            time.sleep(.025*2**min(i,5))

def split(seed,g):
    return int.from_bytes(hashlib.sha256(f'{seed}:split:{g}'.encode()).digest()[:8],'big')%100<10

def teacher_params(values):
    result={}
    for item in values:
        name, sep, value=item.partition('=')
        if not sep or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',name) or not re.fullmatch(r'-?[0-9]+',value) or name in result:
            raise ValueError('invalid or duplicate native teacher parameter: '+item)
        result[name]=int(value)
    return dict(sorted(result.items()))

def cfg(a):
    c=dict(schema='n6-scale100-v1',engine_sha256=sha(a.engine),net_sha256=sha(a.net),
                seed=a.seed,hash=a.hash,block_games=a.block_games,opening_plies=a.opening,
                max_plies=a.max_plies,sample_every=a.sample_every,profile=a.profile,
                deep_percent=a.deep_percent,validation_percent=10,nodes=node_budget(a))
    params=teacher_params(getattr(a,'teacher_param',[]))
    if params:c['teacher_params']=params
    return c

def check_block(path,index,c,receipts=True):
    # Capped at block_games*max_plies; process complete blocks, never partials.
    base=path/'block-0'
    led=(base/'games.tsv').read_text().splitlines(); first=index*c['block_games']
    if len(led)!=c['block_games']:raise ValueError('incomplete ledger')
    gs=[[],[]];wins=[[],[]];counts=[[],[]];unfinished=0
    for i,line in enumerate(led):
        g,s,w,n,why=line.split('\t');g,s,w,n=map(int,(g,s,w,n))
        if g!=first+i or s!=split(c['seed'],g) or not 0<=n<=c['max_plies'] or why not in REASONS or w not in (-2,-1,0,1) or (w==-2)!=(why=='ply-limit') or (w in (0,1))!=(why=='checkmate') or (w==-2 and n):
            raise ValueError('bad ledger row '+line)
        unfinished+=w==-2
        gs[s].append(g);wins[s].append(w);counts[s].append(n)
    logs=[json.loads(line) for line in (path/'worker.log').read_text().splitlines()]
    if len(logs)!=len(led):raise ValueError('incomplete replay trajectories')
    for line,log in zip(led,logs):
        g,s,w,n,why=line.split('\t')
        if (log['index'],log['winner'],log['rows'],log['reason'])!=(int(g),int(w),int(n),why) or len(log['moves'])>c['max_plies'] or log['nodes']<0 or log['searches']<0:
            raise ValueError('trajectory/ledger mismatch')
        if c['profile']=='target40' and (log.get('target_deep_rows')!=int(n) or type(log.get('target_deep_searches')) is not int or not int(n)<=log['target_deep_searches']<=log['searches']):
            raise ValueError('target40 deep-search accounting mismatch')
        if c['profile'] in ('spike-forced','spike-rapid-forced') and (type(log.get('forced_skips')) is not int or log['forced_skips']<0 or log['searches']+log['forced_skips']!=max(0,len(log['moves'])-c['opening_plies'])):
            raise ValueError('forced move accounting mismatch')
    hashes={'games.tsv':sha(base/'games.tsv'),'worker.log':sha(path/'worker.log')};totals={}
    for s,name in enumerate(('train','validation')):
        p=base/(name+'.btd'); hashes[p.name]=sha(p)
        n=sum(counts[s]);totals[name]=n
        if p.stat().st_size!=32*n:raise ValueError('bad shard size')
        if not n:continue
        rows=np.fromfile(p,dtype=ROW)
        if not np.array_equal(rows['game'],np.repeat(gs[s],counts[s])):
            raise ValueError('record/game ID mismatch')
        w=np.repeat(wins[s],counts[s])
        if np.any(rows['stm']>1) or np.any(rows['wdl']!=np.where(w==-1,1,np.where(w==rows['stm'],2,0))) or np.any(abs(rows['score'].astype('i4'))>1000):
            raise ValueError('record WDL/score mismatch')
        raw=rows.view('u1').reshape(-1,32)
        occ=BITS[raw[:,:8]].sum(axis=1)
        codes=np.empty((n,32),dtype='u1');codes[:,::2]=raw[:,8:24]&15;codes[:,1::2]=raw[:,8:24]>>4
        valid=np.arange(32)[None,:]<occ[:,None]
        if np.any((occ<2)|(occ>32)) or np.any(codes[valid]>11) or np.any(codes[~valid]) or np.any(((codes==5)&valid).sum(axis=1)!=1) or np.any(((codes==11)&valid).sum(axis=1)!=1):
            raise ValueError('bad packed pieces')
    report=dict(index=index,first=first,games=len(led),unfinished=unfinished,rows=totals,files=hashes,
                config_sha256=hashlib.sha256(json.dumps(c,sort_keys=True).encode()).hexdigest())
    if receipts and json.loads((path/'receipt.json').read_text())!=report:raise ValueError('receipt mismatch')
    return report

def scan(root,c):
    found={}
    for p in root.iterdir():
        m=BLOCK.fullmatch(p.name)
        if m:
            i=int(m[1]);found[i]=check_block(p,i,c)
    return found

def one(a,c,index):
    # A previous failed attempt cannot be mistaken for a committed block.
    tmp=Path(tempfile.mkdtemp(prefix=f'.attempt-{index:09}-',dir=a.root))
    first=index*c['block_games']
    cmd=[str(a.engine),'--eval-file',str(a.net),'--btd-dir',str(tmp),'--native-openings',
         '--split-seed',str(c['seed']),'--block-games',str(c['block_games']),
         '--hash',str(c['hash']),'--random-plies',str(c['opening_plies']),'--max-plies',str(c['max_plies']),
         '--sample-every',str(c['sample_every']),'--nodes',str(c['nodes'])]
    if c['profile'] not in FIXED_PROFILES:cmd+=['--experimental-soft-profile',c['profile'],'--deep-sample-percent',str(c['deep_percent'])]
    for name,value in c.get('teacher_params',{}).items():cmd+=['--param',f'{name}={value}']
    with (tmp/'worker.log').open('wb') as log:
        subprocess.run(cmd,input=''.join(f'{g}\n' for g in range(first,first+c['block_games'])).encode(),
                       stdout=log,stderr=subprocess.STDOUT,check=True,timeout=a.timeout)
    if cfg(a)!=c:raise ValueError('teacher changed; unpublished attempt quarantined')
    report=check_block(tmp,index,c,False)
    save(tmp/'receipt.json',report);publish(tmp,a.root/f'chunk-{index:09}')
    return report

def totals(found):
    return {s:sum(r['rows'][s] for r in found.values()) for s in ('train','validation')}

def run(a):
    if not(a.execute and a.exclusive_cpu_confirmed and a.owner_approved_datagen):raise ValueError('explicit exclusive execution approval required')
    if a.profile!='warm40' and not a.experimental_profile_confirmed:raise ValueError('experimental profile must be explicitly confirmed, never default')
    if a.raw_train_target>5_000_000 and not a.scale_approved:raise ValueError('above pilot scale requires separate approval after quality/strength gate')
    node_budget(a)  # Reject incompatible profiles before creating output/locks.
    if not (1<=a.workers<=16 and 1<=a.block_games<=500 and 1<=a.hash<=256 and 0<=a.opening<=24 and 40<=a.max_plies<=512 and 1<=a.sample_every<=20 and 0<=a.deep_percent<=100 and (a.profile not in ('warm40','target40') or a.deep_percent==0) and 0<=a.seed<2**64 and 0<a.raw_train_target<=200_000_000 and a.max_games%a.block_games==0 and 0<a.max_games<=2**32):
        raise ValueError('invalid campaign limits')
    a.root.mkdir(parents=True,exist_ok=True)
    lock=a.root/'owner.lock';lock.mkdir()
    try:
        c=cfg(a);m=a.root/'campaign.json'
        if m.exists():
            if json.loads(m.read_text())!=c:raise ValueError('teacher/config mismatch')
        else:
            if any(BLOCK.fullmatch(p.name) for p in a.root.iterdir()):raise ValueError('missing campaign')
            save(m,c)
        found=scan(a.root,c);start=time.perf_counter();initial=totals(found)['train']
        if any((i+1)*c['block_games']>a.max_games for i in found):raise ValueError('max-games below existing prefix')
        limit=a.max_games//a.block_games
        missing=iter(i for i in range(limit) if i not in found)
        from itertools import islice
        t=totals(found);unfinished=sum(r['unfinished'] for r in found.values())
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
            while t['train']<a.raw_train_target:
                # only one wave in flight, bounded overshoot; recover missing chunk IDs first
                ids=list(islice(missing,a.workers))
                if not ids:break
                if shutil.disk_usage(a.root).free < max(2*1024**3, a.workers*a.block_games*a.max_plies*64):
                    raise OSError('disk reserve low')
                for r in pool.map(lambda i:one(a,c,i),ids):
                    found[r['index']]=r;unfinished+=r['unfinished']
                    for label in t:t[label]+=r['rows'][label]
                print(json.dumps(dict(**t,raw_train_rows_s=(t['train']-initial)/max(.001,time.perf_counter()-start),
                                      games=len(found)*c['block_games'],unfinished=unfinished)),flush=True)
        if cfg(a)!=c:raise ValueError('teacher changed during campaign; quarantine')
        t=totals(found)
        print(json.dumps(dict(status='raw-quarantine',target_reached=t['train']>=a.raw_train_target,rows=t,unique_train_rows=None,release_approved=False)))
        if t['train']<a.raw_train_target:raise RuntimeError('game cap reached before raw target; extend max-games explicitly')
    finally:lock.rmdir()

def key_array(raw):
    a=raw.view(ROW).reshape(-1)
    k=np.empty(len(a),dtype=np.dtype([(f,KEY.fields[f][0]) for f in FIELDS]))
    for f in FIELDS:k[f]=a[f]
    return k

def pack(a):
    if not a.exclusive_cpu_confirmed:raise ValueError('exclusive CPU required')
    if a.out.exists():raise FileExistsError(a.out)
    lock=a.root/'owner.lock';lock.mkdir()
    try:
        c=json.loads((a.root/'campaign.json').read_text());found=scan(a.root,c)
        if not found or sorted(found)!=list(range(max(found)+1)):raise ValueError('empty or gapped campaign')
        raw_count=sum(sum(x['rows'].values()) for x in found.values())
        a.out.parent.mkdir(parents=True,exist_ok=True)
        if shutil.disk_usage(a.out.parent).free<raw_count*70+512*1024**2:raise OSError('insufficient dedup/output reserve')
        before=sha(a.exclude_keys);excludes=[]
        for line in a.exclude_keys.read_text().splitlines():
            if not line.strip():continue
            k=bytes.fromhex(line.strip())
            if len(k)!=25:raise ValueError('bad 25-byte exclusion key')
            excludes.append(k[:24]+b'\0\0\0'+k[24:]+b'\0'*4)
        if not excludes:raise ValueError('empty holdout exclusions')
        excl=key_array(np.frombuffer(b''.join(excludes),dtype='u1').reshape(-1,32));excl.sort()
        if sha(a.exclude_keys)!=before:raise ValueError('exclusions changed')
        with tempfile.TemporaryDirectory(prefix='.scale-pack-',dir=a.out.parent) as tmp:
            tmp=Path(tmp);src=tmp/'source';src.mkdir();files=[]
            # Consolidate tiny raw chunks before partitioning. Avoid millions
            # of file opens on Windows in the external-memory dedup stage.
            for label in ('train','validation'):
                f=None;current=0;number=0
                def close_source():
                    nonlocal f,current,number
                    if f is not None:
                        name=Path(f.name).name;f.flush();f.close()
                        files.append(dict(file=name,split=label,rows=current,sha256=sha(src/name)))
                        f=None;current=0;number+=1
                for i,r in sorted(found.items()):
                    p=a.root/f'chunk-{i:09}'/'block-0'/(label+'.btd')
                    with p.open('rb') as raw:
                        h=hashlib.sha256()
                        while (data:=raw.read(32*262144)):
                            h.update(data)
                            if len(data)%32:raise ValueError('truncated source')
                            offset=0
                            while offset<len(data):
                                if f is None:f=(src/f'{label}-{number:05}.btd').open('wb')
                                n=min((1_000_000-current)*32,len(data)-offset)
                                f.write(data[offset:offset+n]);offset+=n;current+=n//32
                                if current==1_000_000:close_source()
                        if h.hexdigest()!=r['files'][p.name]:raise ValueError('raw shard changed')
                close_source()
            save(src/'manifest.json',dict(schema=1,format='BTDATA1',record_bytes=32,rows=totals(found),files=files))
            masks=tmp/'masks';rep=audit(src,masks,buckets=512,chunk_rows=262144,max_bucket_mib=256)
            dest=tmp/'pack';dest.mkdir();outfiles=[];counts={'train':0,'validation':0};excluded=0
            # Consolidate tiny raw shards into manageable 1M-row mmap shards.
            # Write sequentially, and expose only a fully built manifest.
            for label in ('train','validation'):
                f=None;current=0;number=0
                def close():
                    nonlocal f,current,number
                    if f is not None:
                        name=Path(f.name).name;f.flush();os.fsync(f.fileno());f.close()
                        outfiles.append(dict(file=name,split=label,rows=current,sha256=sha(dest/name)))
                        f=None;current=0;number+=1
                for e in rep['files']:
                    if e['split']!=label or not e['rows']:continue
                    rows=np.memmap(src/e['file'],mode='r',dtype='u1',shape=(e['rows'],32))
                    keep=np.memmap(masks/e['mask'],mode='r',dtype='u1')
                    if len(keep)!=len(rows) or sha(masks/e['mask'])!=e['mask_sha256']:raise ValueError('mask mismatch')
                    for lo in range(0,len(rows),262144):
                        batch=np.ascontiguousarray(rows[lo:lo+262144][keep[lo:lo+262144]==1])
                        keys=key_array(batch);ix=np.searchsorted(excl,keys);hit=(ix<len(excl))&(excl[np.minimum(ix,len(excl)-1)]==keys)
                        excluded+=int(hit.sum());batch=batch[~hit];offset=0
                        while offset<len(batch):
                            if f is None:f=(dest/f'{label}-{number:05}.btd').open('wb')
                            n=min(1_000_000-current,len(batch)-offset);batch[offset:offset+n].tofile(f);offset+=n;current+=n;counts[label]+=n
                            if current==1_000_000:close()
                    del rows,keep
                close()
            if sha(a.exclude_keys)!=before or not all(counts.values()) or sum(counts.values())+excluded+rep['duplicates']!=raw_count:
                raise ValueError('pack accounting or empty split')
            manifest=dict(schema=1,format='BTDATA1',record_bytes=32,status='quarantine-not-training-approved',
                          rows=counts,files=outfiles,source_campaign_sha256=sha(a.root/'campaign.json'),
                          sources=[dict(index=i,receipt_sha256=sha(a.root/f'chunk-{i:09}'/'receipt.json')) for i in sorted(found)],
                          excluded_keys_sha256=before,duplicates=rep['duplicates'],excluded=excluded,release_approved=False)
            save(dest/'manifest.json',manifest);publish(dest,a.out)
            print(json.dumps({k:v for k,v in manifest.items() if k not in ('files','sources')}))
    finally:lock.rmdir()

def train_plan(a):
    import sys
    m=json.loads((a.pack/'manifest.json').read_text())
    if (m.get('format'),m.get('record_bytes'))!=('BTDATA1',32) or m['rows']['train']<a.stage:
        raise ValueError('verified unique training target not reached')
    sums={'train':0,'validation':0}
    for e in m['files']:
        p=a.pack/e['file']
        if Path(e['file']).name!=e['file'] or p.stat().st_size!=32*e['rows'] or sha(p)!=e['sha256']:
            raise ValueError('bad training shard')
        sums[e['split']]+=e['rows']
    if sums!=m['rows'] or not all(sums.values()) or a.width<a.init_width or a.out.exists():
        raise ValueError('bad pack/width/output')
    base=Path(__file__).resolve().parents[1];commands=[]
    def tool(name,*args):return [sys.executable,str(base/'tools'/name),*map(str,args)]
    init=a.checkpoint
    if a.width>a.init_width:
        init=a.out.with_name(a.out.name+'-widened.pt')
        commands.append(tool('n6_widen_nnue.py','--source',a.checkpoint,'--out',init,'--hidden',a.width,'--seed',6))
    commands.append(tool('nnue_train.py','--pack',a.pack,'--out',a.out,'--hidden',a.width,'--arch',2,'--bucket-scheme',1,
        '--init-checkpoint',init,'--epochs',a.epochs,'--batch',8192,'--lr','3e-5','--lr-final-ratio','0.1',
        '--wdl-lambda',a.wdl_lambda,'--qat','--seed',6,'--device','cuda','--owner-approved-gpu','--threads',4,
        '--stream-chunk-rows',262144,'--checkpoint-every',1000,'--save-best'))
    commands.append(tool('nnue_export.py','--run',a.out,'--pack',a.pack,'--checkpoint','best.pt','--engine',a.engine,
        '--out',a.out.with_suffix('.bnn'),'--report',a.out.with_name(a.out.name+'-q3.json')))
    steps=a.epochs*(sums['train']//8192)
    print(json.dumps(dict(status='PLAN ONLY, independent replay/data QC and owner approval required',pack_sha256=sha(a.pack/'manifest.json'),
        checkpoint_sha256=sha(a.checkpoint),engine_sha256=sha(a.engine),width=a.width,steps=steps,
        training_hours_at_measured_steps_s=steps/a.steps_s/3600 if a.steps_s else None,
        commands=commands,executed=False,release_approved=False),indent=2))

def replay(a):
    # Independent python-chess audit: requires the owner's QA venv.
    import chess, random
    c=json.loads((a.root/'campaign.json').read_text());found=scan(a.root,c)
    ids=[i for i in sorted(found)]
    if not ids or a.games<1:raise ValueError('empty campaign or invalid sample')
    n=len(ids)*c['block_games'];rng=random.Random(310721)
    selected=set(rng.sample(range(n),min(n,a.games)));selected_chunks={x//c['block_games'] for x in selected}
    checked=0
    for j,i in enumerate(ids):
        if j not in selected_chunks:continue
        d=a.root/f'chunk-{i:09}';base=d/'block-0'
        ledger=(base/'games.tsv').read_text().splitlines()
        offset=[0,0]
        with (base/'train.btd').open('rb') as f0,(base/'validation.btd').open('rb') as f1:
            fs=(f0,f1)
            for k,(line,led) in enumerate(zip((d/'worker.log').read_text().splitlines(),ledger)):
                _,sp,_,nr,_=led.split('\t');sp,nr=int(sp),int(nr);begin=offset[sp];offset[sp]+=nr
                if j*c['block_games']+k not in selected:continue
                log=json.loads(line);b=chess.Board();eligible=[];forced=0
                for ply,u in enumerate(log['moves']):
                    if b.is_game_over(claim_draw=True):raise ValueError('trajectory played beyond terminal')
                    move=b.parse_uci(u)
                    if c['profile'] in ('spike-forced','spike-rapid-forced') and ply>=c['opening_plies'] and (b.is_check() or b.is_capture(move) or move.promotion) and b.legal_moves.count()==1:forced+=1
                    if ply>=c['opening_plies'] and (ply-c['opening_plies'])%c['sample_every']==0 and not b.is_check() and not b.is_capture(move) and not move.promotion:
                        nib=bytearray(16)
                        for q,sq in enumerate(chess.scan_forward(b.occupied)):
                            p=b.piece_at(sq);code=p.piece_type-1+(0 if p.color==chess.WHITE else 6)
                            nib[q//2]|=code<<(4*(q%2))
                        eligible.append(int(b.occupied).to_bytes(8,'little')+bytes(nib)+bytes([0 if b.turn==chess.WHITE else 1]))
                    b.push(move)
                if c['profile'] in ('spike-forced','spike-rapid-forced') and forced!=log['forced_skips']:raise ValueError('independent forced move mismatch')
                out=b.outcome(claim_draw=True)
                expected=-2 if out is None else -1 if out.winner is None else 0 if out.winner==chess.WHITE else 1
                if expected!=log['winner']:raise ValueError('independent WDL mismatch in '+str(log['index']))
                fs[sp].seek(begin*32);last=-1
                for _ in range(nr):
                    r=fs[sp].read(32)
                    try:last=eligible.index(r[:24]+r[27:28],last+1)
                    except ValueError:raise ValueError('record is not an eligible position on its own trajectory')
                checked+=1
    print(json.dumps(dict(checked_games=checked,total_games=n,scope='sampled legal trajectories, WDL and record identity/order, not full training approval',release_approved=False)))


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='mode',required=True)
    q=sub.add_parser('plan');q.add_argument('--accepted-train-rows-s',type=float,required=True)
    q.add_argument('--retention',type=float,default=.65,help='train unique / raw train rows')
    r=sub.add_parser('run')
    for s in ('engine','net','root'):r.add_argument('--'+s,type=lambda x:Path(x).resolve(),required=True)
    for k,v in [('workers',12),('hash',32),('seed',7),('block-games',64),('opening',8),('max-plies',400),('sample-every',1),('deep-percent',0),('nodes',40000),('max-games',1000000),('raw-train-target',3000000),('timeout',1800)]:
        r.add_argument('--'+k,type=int,default=v)
    r.add_argument('--teacher-param',action='append',default=[])
    r.add_argument('--profile',choices=('warm40','fixed-low','spike-narrow','spike-predict','spike-yield','spike-rapid','spike-forced','spike-rapid-forced','target40'),default='warm40',
                   help='fixed-low: explicit --nodes 2000..8000, no soft profile/deep sampling; separate campaign root')
    for k in ('execute','exclusive-cpu-confirmed','owner-approved-datagen','experimental-profile-confirmed','scale-approved'):
        r.add_argument('--'+k,action='store_true')
    s=sub.add_parser('pack')
    for k in ('root','out','exclude-keys'):s.add_argument('--'+k,type=lambda x:Path(x).resolve(),required=True)
    s.add_argument('--exclusive-cpu-confirmed',action='store_true')
    t=sub.add_parser('train-plan')
    for k in ('pack','checkpoint','engine','out'):t.add_argument('--'+k,type=lambda x:Path(x).resolve(),required=True)
    t.add_argument('--stage',type=int,choices=STAGES,required=True)
    for k in ('width','init-width'):t.add_argument('--'+k,type=int,choices=(256,512,768,1024),required=True)
    t.add_argument('--epochs',type=int,choices=(1,2,3),default=2);t.add_argument('--wdl-lambda',type=float,choices=(0,.15),default=0)
    t.add_argument('--steps-s',type=float,default=0)
    v=sub.add_parser('replay');v.add_argument('--root',type=Path,required=True);v.add_argument('--games',type=int,default=1000);v.add_argument('--exclusive-cpu-confirmed',action='store_true')
    a=p.parse_args()
    if a.mode=='plan':
        if not(a.accepted_train_rows_s>0 and 0<a.retention<=1):p.error('invalid rate/retention')
        print(json.dumps([dict(unique_train_rows=x,raw_train_rows_needed=round(x/a.retention),hours=x/a.accepted_train_rows_s/3600,raw_BTD_GB=x/a.retention/.9*32/1e9) for x in STAGES],indent=2))
    elif a.mode=='run':run(a)
    elif a.mode=='pack':pack(a)
    elif a.mode=='train-plan':train_plan(a)
    else:
        if not a.exclusive_cpu_confirmed:p.error('exclusive CPU required for replay')
        lock=a.root/'owner.lock';lock.mkdir()
        try:replay(a)
        finally:lock.rmdir()
if __name__=='__main__':main()

