#!/usr/bin/env python3
"""Bounded hybrid-label pilot. Only own TRAIN games; no test/SPRT games.
Plan exact quiet positions before search; preserve full game history.
Historical WDL stays explicitly unapproved for mixed-WDL training.
"""
import argparse,concurrent.futures,hashlib,json,os,shutil,sqlite3,subprocess,tempfile,time
from pathlib import Path
import chess,chess.pgn
from n6_scale100 import sha,save,publish
from n6_mix_packs import load_pack


def key(board):
    n=bytearray(16)
    for i,sq in enumerate(chess.scan_forward(board.occupied)):
        p=board.piece_at(sq);v=p.piece_type-1+(0 if p.color else 6)
        n[i//2]|=v<<(4*(i%2))
    return int(board.occupied).to_bytes(8,'little')+bytes(n)+bytes([0 if board.turn else 1])


def prepare(a):
    if not a.own_training_only_confirmed or not a.exclusive_cpu_confirmed:raise ValueError('confirm own training-only games and exclusive CPU; no SPRT/holdout games')
    if a.out.exists() or not 1<=a.max_rows<=1_000_000 or not 0<=a.deep_percent<=100:raise ValueError('bounded pilot only')
    pin=sha(a.pgn);xp=sha(a.exclude);a.out.parent.mkdir(parents=True,exist_ok=True)
    t=time.perf_counter();count=games=old_plies=excluded=duplicates=0
    splits={'train':0,'validation':0};sources=[]
    with tempfile.TemporaryDirectory(prefix='.selected-plan-',dir=a.out.parent) as tmp:
        dest=Path(tmp)/'plan';dest.mkdir();db=sqlite3.connect(Path(tmp)/'keys.sqlite');db.execute('CREATE TABLE seen(k BLOB PRIMARY KEY) WITHOUT ROWID')
        keys=[bytes.fromhex(l.strip()) for l in a.exclude.read_text().splitlines() if l.strip()]
        if not keys or any(len(k)!=25 or k[-1]>1 for k in keys):raise ValueError('bad holdout exclusions')
        db.executemany('INSERT OR IGNORE INTO seen VALUES (?)',((k,) for k in keys));hold=set(keys)
        for source in a.exclude_pack:
            m,p=load_pack(source);sources.append(dict(path=str(source),manifest_sha256=p))
            for e in m['files']:
                with (source/e['file']).open('rb') as f:
                    while data:=f.read(16384*32):
                        db.executemany('INSERT OR IGNORE INTO seen VALUES (?)',((data[i:i+24]+data[i+27:i+28],) for i in range(0,len(data),32)))
            db.commit()
        with a.pgn.open(encoding='utf-8-sig',errors='strict') as src,(dest/'jobs.jsonl').open('w',encoding='utf-8') as jobs:
            while count<a.max_rows:
                g=chess.pgn.read_game(src)
                if g is None:break
                if g.errors:raise ValueError('invalid PGN')
                b=g.board();moves=list(g.mainline_moves());winner={'1-0':0,'0-1':1,'1/2-1/2':-1}.get(g.headers.get('Result'))
                if b.fen()!=chess.STARTING_FEN or b.chess960 or winner is None or len(moves)>512 or len(moves)<=8:continue
                candidates=[];uct=[]
                for ply,move in enumerate(moves):
                    if b.is_game_over(claim_draw=True) or not b.is_legal(move):raise ValueError('PGN continued beyond terminal or illegal move')
                    uct.append(move.uci())
                    if ply>=8 and not b.is_check() and not b.is_capture(move) and not move.promotion and b.halfmove_clock<100:
                        candidates.append((ply,key(b)))
                    b.push(move)
                out=b.outcome(claim_draw=True)
                if out is None:continue # no inferred old WDL from adjudication/resignation
                if (-1 if out.winner is None else 0 if out.winner else 1)!=winner:raise ValueError('historical result mismatch')
                gid=games;games+=1;old_plies+=len(moves)
                gh=hashlib.sha256(' '.join(uct).encode()).digest();sp='validation' if int.from_bytes(gh[:8],'big')%10==0 else 'train'
                selected=[]
                for ply,k in candidates:
                    if k in hold:excluded+=1;continue
                    if not db.execute('INSERT OR IGNORE INTO seen VALUES (?)',(k,)).rowcount:duplicates+=1;continue
                    deep=int.from_bytes(hashlib.sha256(gh+ply.to_bytes(4,'little')).digest()[:8],'big')%100<a.deep_percent
                    selected.append([ply,'d' if deep else {'narrow':'n','rapid':'r','scout':'q'}[getattr(a,'profile','narrow')],k.hex()]);splits[sp]+=1;count+=1
                    if count>=a.max_rows:break
                if selected:jobs.write(json.dumps(dict(id=gid,split=sp,winner=winner,moves=uct,selected=selected),separators=(',',':'))+'\n')
                if games%128==0:db.commit()
        db.close()
        if not all(splits.values()) or sha(a.pgn)!=pin or sha(a.exclude)!=xp:raise ValueError('empty split or changed source')
        for s in sources:
            if sha(Path(s['path'])/'manifest.json')!=s['manifest_sha256']:raise ValueError('excluded pack changed')
        r=dict(schema=1,status='selected-relabel-plan',pgn_sha256=pin,excluded_keys_sha256=xp,excluded_packs=sources,
               selected=splits,games=games,source_plies=old_plies,duplicates_or_existing=duplicates,excluded=excluded,
               deep_percent=a.deep_percent,profile=getattr(a,'profile','narrow'),jobs_sha256=sha(dest/'jobs.jsonl'),seconds=time.perf_counter()-t,
               old_wdl_policy='historical game outcome; score-only candidate recommended',release_approved=False)
        save(dest/'plan.json',r);publish(dest,a.out);return r


def evaluate(a):
    if not a.exclusive_cpu_confirmed or not a.owner_approved_relabel:raise ValueError('explicit exclusive relabel approval required')
    if not 1<=a.workers<=16 or not 1<=a.hash<=256 or not 1<=a.block_games<=128:raise ValueError('bad worker limits')
    m=json.loads((a.plan/'plan.json').read_text());pp=sha(a.plan/'plan.json');jp=sha(a.plan/'jobs.jsonl')
    if m['status']!='selected-relabel-plan' or m['jobs_sha256']!=jp or sha(a.engine)!=a.expected_engine_sha or sha(a.net)!=a.expected_net_sha:raise ValueError('plan/teacher mismatch')
    a.out.mkdir(parents=True,exist_ok=True);lock=a.out/'owner.lock';lock.mkdir();t=time.perf_counter()
    try:
        config=dict(plan_sha256=pp,engine_sha256=a.expected_engine_sha,net_sha256=a.expected_net_sha,hash=a.hash,teacher_params=a.teacher_param,block_games=a.block_games)
        cf=a.out/'campaign.json'
        if cf.exists():
            if json.loads(cf.read_text())!=config:raise ValueError('campaign mismatch')
        else:save(cf,config)
        totals={'train':0,'validation':0};searched=nodes=0;files=[];completed=0;fresh_train=0;fresh_searched=0
        def one(task):
            index,js=task;dest=a.out/f'block-{index:06d}';expected=sum(len(j['selected']) for j in js)
            if dest.exists():
                r=json.loads((dest/'receipt.json').read_text())
                if r['count']!=expected or r['input_sha256']!=hashlib.sha256(json.dumps(js,sort_keys=True).encode()).hexdigest() or any(sha(dest/e['file'])!=e['sha256'] for e in r['files']):raise ValueError('bad resume receipt')
                return r,False
            inp=''.join(f"{j['id']}\t{' '.join(j['moves'])}\t{' '.join(f'{p}:{m}' for p,m,k in j['selected'])}\n" for j in js)
            raw=subprocess.run([str(a.engine),'label-selected',str(a.net),str(a.hash),*a.teacher_param],input=inp.encode(),capture_output=True,check=True,timeout=600).stdout.decode('ascii').splitlines()
            if len(raw)!=expected:raise ValueError('missing selected label')
            i=0;counts={'train':0,'validation':0};n=0
            with tempfile.TemporaryDirectory(prefix=f'.label-{index}-',dir=a.out) as tmp:
                p=Path(tmp)/'payload';p.mkdir()
                with (p/'train.btd').open('wb') as ft,(p/'validation.btd').open('wb') as fv:
                    fs={'train':ft,'validation':fv}
                    for j in js:
                        b=chess.Board();want={x[0]:x[1:] for x in j['selected']}
                        for ply,u in enumerate(j['moves']):
                            move=b.parse_uci(u)
                            if ply in want:
                                mode,k=want[ply];g,s,md,score,depth,best,nn,rec=raw[i].split('\t');i+=1
                                bestmove=b.parse_uci(best);typ,v=score.split();v=int(v)
                                if (int(g),int(s),md)!=(j['id'],ply,mode) or key(b).hex()!=k or int(depth)<1 or int(nn)<1 or typ not in ('cp','mate') or b.is_check() or b.is_capture(move) or move.promotion:raise ValueError('native label identity mismatch')
                                n+=int(nn);eligible=typ=='cp' and -1000<=v<=1000 and not b.is_capture(bestmove) and not bestmove.promotion
                                if (rec!='-')!=eligible:raise ValueError('native quiet filter mismatch')
                                if eligible:
                                    r=bytearray.fromhex(rec)
                                    if len(r)!=32 or r[:24]+r[27:28]!=key(b) or int.from_bytes(r[24:26],'little',signed=True)!=v or int.from_bytes(r[28:32],'little')!=j['id'] or r[26]!=255:raise ValueError('native record mismatch')
                                    r[26]=1 if j['winner']==-1 else 2 if j['winner']==r[27] else 0
                                    fs[j['split']].write(r);counts[j['split']]+=1
                            b.push(move)
                    for f in fs.values():f.flush();os.fsync(f.fileno())
                r=dict(index=index,count=expected,nodes=n,rows=counts,input_sha256=hashlib.sha256(json.dumps(js,sort_keys=True).encode()).hexdigest(),
                    files=[dict(file=s+'.btd',split=s,rows=counts[s],sha256=sha(p/(s+'.btd'))) for s in counts])
                save(p/'receipt.json',r);publish(p,dest);return r,True
        from itertools import islice
        with (a.plan/'jobs.jsonl').open() as f,concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
            while True:
                tasks=[]
                for _ in range(a.workers):
                    js=[json.loads(l) for l in islice(f,a.block_games)]
                    if not js:break
                    tasks.append((completed+len(tasks),js))
                if not tasks:break
                for r,fresh in pool.map(one,tasks):
                    if fresh:fresh_train+=r['rows']['train'];fresh_searched+=r['count']
                    completed+=1;searched+=r['count'];nodes+=r['nodes']
                    for s in totals:totals[s]+=r['rows'][s]
                    files.extend(dict(e,file=f'block-{r["index"]:06d}/'+e['file']) for e in r['files'])
                print(json.dumps(dict(searched=searched,accepted=totals,blocks=completed)),flush=True)
        if searched!=sum(m['selected'].values()) or not all(totals.values()) or jp!=sha(a.plan/'jobs.jsonl') or pp!=sha(a.plan/'plan.json') or any(sha(p)!=v for p,v in ((a.engine,a.expected_engine_sha),(a.net,a.expected_net_sha))):raise ValueError('accounting/source mismatch')
        # Consolidate only on complete result; preserve immutable resume blocks.
        final=a.out/'pack'
        if not final.exists():
            with tempfile.TemporaryDirectory(prefix='.pack-',dir=a.out) as d:
                dest=Path(d)/'data';dest.mkdir();entries=[]
                for i,e in enumerate(files):
                    src=a.out/e['file'];name=f'{e["split"]}-{i:06d}.btd'
                    try:os.link(src,dest/name)
                    except OSError:shutil.copyfile(src,dest/name)
                    entries.append(dict(e,file=name))
                manifest=dict(schema=1,format='BTDATA1',record_bytes=32,rows=totals,files=entries,teacher_net_sha256=a.expected_net_sha,
                    teacher_engine_sha256=a.expected_engine_sha,teacher_score_field='score_cp',plan_sha256=pp,excluded_keys_sha256=m['excluded_keys_sha256'],status='historical-wdl-score-only-quarantine',release_approved=False)
                save(dest/'manifest.json',manifest);publish(dest,final)
        fm,_=load_pack(final)
        if fm['rows']!=totals or fm['plan_sha256']!=pp or fm['teacher_engine_sha256']!=a.expected_engine_sha or fm['teacher_net_sha256']!=a.expected_net_sha or [e['sha256'] for e in fm['files']]!=[e['sha256'] for e in files]:raise ValueError('existing pack mismatch')
        dt=time.perf_counter()-t;return dict(status='relabel-pack-ready-quarantine',rows=totals,searched=searched,nodes=nodes,seconds=dt,fresh_train_rows=fresh_train,fresh_searched=fresh_searched,accepted_train_rows_s=fresh_train/dt,release_approved=False)
    finally:lock.rmdir()


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='mode',required=True)
    q=sub.add_parser('prepare')
    for k in ('pgn','exclude','out'):q.add_argument('--'+k,type=lambda x:Path(x).resolve(),required=True)
    q.add_argument('--exclude-pack',type=lambda x:Path(x).resolve(),action='append',default=[]);q.add_argument('--max-rows',type=int,default=100000);q.add_argument('--deep-percent',type=int,default=10);q.add_argument('--profile',choices=('narrow','rapid','scout'),default='narrow',help='rapid/scout are unapproved label experiments')
    for k in ('own-training-only-confirmed','exclusive-cpu-confirmed'):q.add_argument('--'+k,action='store_true')
    r=sub.add_parser('run')
    for k in ('plan','engine','net','out'):r.add_argument('--'+k,type=lambda x:Path(x).resolve(),required=True)
    for k in ('expected-engine-sha','expected-net-sha'):r.add_argument('--'+k,required=True)
    r.add_argument('--workers',type=int,default=12);r.add_argument('--hash',type=int,default=32);r.add_argument('--block-games',type=int,default=16);r.add_argument('--teacher-param',action='append',default=[])
    for k in ('exclusive-cpu-confirmed','owner-approved-relabel'):r.add_argument('--'+k,action='store_true')
    a=p.parse_args();print(json.dumps(prepare(a) if a.mode=='prepare' else evaluate(a),indent=2))
if __name__=='__main__':main()
