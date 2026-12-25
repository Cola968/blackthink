"""Private local-only AVG3 recovery. Dry-run default; no deletion, download or training."""
import argparse, hashlib, json, os, shutil, stat, subprocess, sys
from pathlib import Path, PurePosixPath
SCRIPT=Path(__file__).resolve().parent
M=json.loads((SCRIPT/'AVG3-RETURN-MANIFEST.json').read_text())
BNN='n7/h512-n7a-g14m-avg3.bnn'
RUN='h512-n7a-g14m'
PT=RUN+'/avg3.pt'
PK=M['original_pack']
def need(ok,msg):
    if not ok: raise ValueError(msg)
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def plain(p):
    for x in [p,*p.parents]:
        if x.exists() or x.is_symlink():
            s=x.lstat()
            need(not x.is_symlink() and not getattr(s,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400),'symlink/reparse point: '+str(x))
    return p
def child(root,rel):
    parts=PurePosixPath(rel)
    need(isinstance(rel,str) and not parts.is_absolute() and not '..' in parts.parts and not '\\' in rel and ':' not in rel,'unsafe relative path')
    p=plain(root.joinpath(*parts.parts)); need(p.resolve().is_relative_to(root.resolve()),'path escape')
    return p
def exact(root,rel,want):
    p=child(root,rel)
    if not p.is_file(): return {'status':'MISSING','expected':want}
    got=sha(p)
    return {'status':'PASS' if got==want else 'MISMATCH','expected':want,'actual':got,'size':p.stat().st_size}
def pack_check(root,manifest):
    rel=manifest
    if exact(root,rel,M['pack_manifests'][rel])['status']!='PASS': return {'status':'BLOCK','reason':'manifest missing/mismatch'},{}
    m=json.loads(child(root,rel).read_text()); need(m['format']=='BTDATA1' and m['record_bytes']==32,'invalid pack format')
    base=PurePosixPath(rel).parent.as_posix(); shards={}; split={}
    for f in m['files']:
        name=f['file']; rr=base+'/'+name
        need(rr not in shards and isinstance(f['rows'],int) and f['rows']>0 and f['split'] in ('train','validation','test','val','devval'),'invalid shard duplicate/split/rows')
        want=f['sha256'];need(isinstance(want,str) and len(want)==64 and all(c in '0123456789abcdef' for c in want),'invalid shard hash')
        p=child(root,rr); got=exact(root,rr,want)
        if got['status']!='PASS' or p.stat().st_size!=32*f['rows']: return {'status':'BLOCK','reason':'shard mismatch '+rr},{}
        shards[rr]=want; split[f['split']]=split.get(f['split'],0)+f['rows']
    need('train' in split and 'validation' in split,'missing train/validation')
    return {'status':'PASS','shards':len(shards),'rows_by_split':split},shards
def inspect(root):
    root=plain(root.absolute());need(root.is_dir(),'gen2-run root missing')
    rows={r:exact(root,r,h) for r,h in (M['files']|M['pack_manifests']).items()}
    pack,shards=pack_check(root,PK+'/manifest.json')
    cfg=rows[RUN+'/config.json']['status']=='PASS'
    if cfg: need(json.loads(child(root,RUN+'/config.json').read_text())==M['recipe'],'config recipe differs')
    return {'schema':'BT-AVG3-INTAKE-RECEIPT-V1','files':rows,'original_pack':pack,
      'exact_bnn_ready':rows[BNN]['status']=='PASS',
      'model_only_export_ready':cfg and rows[PT]['status']=='PASS' and pack['status']=='PASS',
      'e18_20_exact':all(rows[RUN+f'/epoch-{i}.pt']['status']=='PASS' for i in [18,19,20]),
      'optimizer_resume_ready':False,'new_data_admitted':False,'champion_approved':False},shards
def fresh_dir(dst,root):
    dst=plain(dst.absolute()); need(not dst.exists(),'output directory already exists')
    need(not dst.resolve().is_relative_to(root.resolve()),'backup/output must be outside original root')
    need(dst.parent.is_dir(),'output parent missing')
    return dst
def backup(root,dst,receipt,shards,with_pack):
    dst=fresh_dir(dst,root); pinned=M['files']|M['pack_manifests']; take={r:h for r,h in pinned.items() if receipt['files'][r]['status']=='PASS'}
    need(bool(take),'no exact files available')
    if with_pack:
        need(receipt['original_pack']['status']=='PASS','original shards not verified')
        take.update(shards)
    need(shutil.disk_usage(dst.parent).free>=sum(child(root,r).stat().st_size for r in take)+64*1024**2,'not enough disk reserve for local copy')
    dst.mkdir(); out={}
    for r,h in take.items():
        src=child(root,r);target=child(dst,r);target.parent.mkdir(parents=True,exist_ok=True)
        with src.open('rb') as a,target.open('xb') as b: shutil.copyfileobj(a,b,1024*1024)
        need(sha(target)==h and sha(src)==h,'copy or original changed: '+r)
        out[r]=h
    with (dst/'BACKUP-RECEIPT.json').open('x') as out_file:out_file.write(json.dumps({'files':out,'all_copies_rehashed':True,'originals_unchanged':True,'pack_shards_included':with_pack,'no_delete':True},indent=2))
    return {'status':'PASS','copied':len(out)}
def engine_check(exe,expected):
    need(expected and len(expected)==64 and '\n' not in str(exe) and '\r' not in str(exe) and sha(plain(exe))==expected,'explicit engine SHA mismatch')
def smoke(root,exe,expected):
    engine_check(exe,expected);net=child(root,BNN);need(sha(net)==M['files'][BNN],'AVG3 weight SHA mismatch')
    p=SCRIPT.parent/'uci_smoke.py';need(blob(p)==M['smoke_git_blob'],'prior UCI smoke blob mismatch')
    subprocess.run([sys.executable,str(p),str(exe),str(net),M['files'][BNN]],check=True,timeout=90)
def export(root,dst,repo,exe,expected,receipt):
    need(receipt['model_only_export_ready'],'exact PT/config/original pack unavailable')
    engine_check(exe,expected)
    for r,h in M['git_blobs'].items():need(blob(child(repo,r))==h,'source git blob mismatch '+r)
    dst=fresh_dir(dst,root);need(shutil.disk_usage(dst.parent).free>=128*1024**2,'insufficient export space')
    dst.mkdir();out=dst/'avg3-reexport.bnn';rep=dst/'export-q3.json'
    args=[sys.executable,'-B',str(child(repo,'tools/nnue_export.py')),'--run',str(child(root,RUN)),'--pack',str(child(root,PK)),'--checkpoint','avg3.pt','--out',str(out),'--report',str(rep),'--engine',str(exe),'--fast-validation']
    subprocess.run(args,cwd=repo,check=True,timeout=1800)
    report=json.loads(rep.read_text());got=sha(out)
    need(report.get('engine_cross_check',{}).get('mismatches')==0 and report['engine_cross_check']['positions']>0,'engine cross-check missing/fail')
    need(report.get('file_sha256')==got,'export report hash mismatch')
    result={'sha256':got,'expected_original':M['files'][BNN],'exact_original':got==M['files'][BNN],'champion_approved':False,'optimizer_resume_ready':False}
    with (dst/'REEXPORT-RECEIPT.json').open('x') as out_file:out_file.write(json.dumps(result,indent=2))
    need(result['exact_original'],'different export; quarantined, not exact AVG3')
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=Path);p.add_argument('--mode',choices=['inspect','backup','smoke','export'],default='inspect');p.add_argument('--out',type=Path);p.add_argument('--include-pack',action='store_true');p.add_argument('--repo',type=Path);p.add_argument('--engine',type=Path);p.add_argument('--engine-sha256')
    a=p.parse_args();root=plain(a.root.absolute()); rec,shards=inspect(root)
    if a.mode=='backup':need(a.out,'backup requires explicit fresh output');rec['backup']=backup(root,a.out,rec,shards,a.include_pack)
    if a.mode=='smoke':need(a.engine and a.engine_sha256,'exact engine and SHA required');smoke(root,a.engine.resolve(),a.engine_sha256)
    if a.mode=='export':need(a.out and a.repo and a.engine and a.engine_sha256,'export requires explicit output, repo and engine SHA');rec['export']=export(root,a.out,a.repo.resolve(),a.engine.resolve(),a.engine_sha256,rec)
    print(json.dumps(rec,indent=2))
    return 0
if __name__=='__main__':sys.exit(main())
