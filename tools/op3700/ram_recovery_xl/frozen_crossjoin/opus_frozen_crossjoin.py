import argparse,hashlib,json,os,re,sys,pathlib
import numpy as np
SCHEMA='BT-EVAL-NOVELTY-CROSSJOIN-v1'
def need(x,msg):
    if not x: raise ValueError(msg)
def check_sha(x):
    need(type(x) is str and re.fullmatch('[0-9a-f]{64}',x),'invalid SHA')
def path_at(base,rel):
    need(type(rel) is str,'invalid path');q=pathlib.Path(rel)
    need(not q.is_absolute() and q.parts and all(x not in ('..','.') for x in q.parts),'unsafe path')
    z=base
    for part in q.parts:
        z=z/part;need(not z.is_symlink(),'symlink forbidden')
    return z
def canon(raw):
    occ=raw[:,:8]; pn=raw[:,8:24]; side=raw[:,27]
    mask=np.unpackbits(occ,axis=1,bitorder='little').astype(bool); n=mask.sum(1)
    pieces=np.empty((len(raw),32),np.uint8);pieces[:,::2]=pn&15;pieces[:,1::2]=pn>>4
    valid=np.arange(32)[None,:]<n[:,None]
    need(np.all((n>=2)&(n<=32)) and np.all(side<=1),'invalid occupancy/stm')
    need(np.all(pieces[valid]<12) and np.all(pieces[~valid]==0),'invalid piece nibbles')
    need(np.all(((pieces==5)&valid).sum(1)==1) and np.all(((pieces==11)&valid).sum(1)==1),'invalid king count')
    expanded=np.full((len(raw),64),255,np.uint8);expanded[mask]=pieces[valid]
    grid=expanded.reshape(-1,8,8);out=np.concatenate([occ,pn,side[:,None]],axis=1)
    for z,swap in [(grid[:,:,::-1],False),(grid[:,::-1,:],True),(grid[:,::-1,::-1],True)]:
        flat=z.reshape(-1,64);ispiece=flat!=255;compact=np.zeros((len(raw),32),np.uint8);p=flat[ispiece]
        if swap:p=np.where(p<6,p+6,p-6).astype(np.uint8)
        compact[valid]=p
        v=np.concatenate([np.packbits(ispiece,axis=1,bitorder='little'),compact[:,::2]+(compact[:,1::2]<<4),(side^int(swap))[:,None]],axis=1)
        diff=v!=out;first=np.argmax(diff,axis=1);less=np.any(diff,axis=1)&(v[np.arange(len(v)),first]<out[np.arange(len(v)),first]);out[less]=v[less]
    return out
def digest_rows(raw):
    return np.fromiter((int.from_bytes(hashlib.sha256(k.tobytes()).digest()[:8],'little') for k in canon(raw)),dtype='<u8',count=len(raw))
def snap(st):return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def read_pinned(p,sha,size=None):
    check_sha(sha);need(p.is_file() and not p.is_symlink(),'invalid pinned file')
    with p.open('rb') as f:
        pre=snap(os.fstat(f.fileno()));b=f.read();need(pre==snap(os.fstat(f.fileno()))==snap(p.stat()),'pinned file changed')
    need((size is None or len(b)==size) and hashlib.sha256(b).hexdigest()==sha,'pinned size/SHA mismatch');return b
def strict_count(x):need(type(x) is int and x>0,'nonpositive count');return x
def candidate_arrays(base,m):
    d=m['candidate_digests'];g=m['candidate_gids'];n=strict_count(d['count']);bb=read_pinned(path_at(base,d['path']),d['sha256'],n*8)
    ds=np.frombuffer(bb,dtype='<u8');need(np.all(ds[1:]>ds[:-1]),'unsorted/duplicate digest')
    ng=strict_count(g['count']);bb=read_pinned(path_at(base,g['path']),g['sha256']);vals=bb.decode('ascii').splitlines();need(len(vals)==ng,'GID count');need(all(re.fullmatch(r'[0-9]+',v) for v in vals),'bad GID')
    gi=[int(v) for v in vals];need(all(0<=v<2**32 for v in gi) and len(set(gi))==ng,'GID bounds/duplicates');return ds,np.array(sorted(gi),dtype='<u4')
def scan_stream(f,ds,gs,chunk):
    h=hashlib.sha256();n=dh=gh=both=0;dset=set();gset=set()
    while True:
        b=f.read(chunk*32)
        if not b:break
        need(len(b)%32==0,'truncated BTD');h.update(b);raw=np.frombuffer(b,dtype=np.uint8).reshape(-1,32)
        d=digest_rows(raw);g=np.ascontiguousarray(raw[:,28:32]).view('<u4').ravel();dm=np.isin(d,ds,kind='sort');gm=np.isin(g,gs,kind='sort')
        n+=len(raw);dh+=int(dm.sum());gh+=int(gm.sum());both+=int((dm&gm).sum());dset.update(map(int,d[dm]));gset.update(map(int,g[gm]))
    return dict(rows=n,sha256=h.hexdigest(),digest_hit_rows=dh,gid_hit_rows=gh,both_hit_rows=both,unique_overlap_rows=dh+gh-both,matched_digests=sorted(dset),matched_gids=sorted(gset))
def scan_pinned(p,entry,ds,gs,chunk):
    check_sha(entry['sha256']);want=strict_count(entry['rows']);need(p.is_file() and not p.is_symlink(),'missing/invalid BTD')
    with p.open('rb') as f:
        pre=snap(os.fstat(f.fileno()));need(pre[2]==want*32,'BTD size/count mismatch');r=scan_stream(f,ds,gs,chunk);need(pre==snap(os.fstat(f.fileno()))==snap(p.stat()),'BTD changed')
    need(r['sha256']==entry['sha256'] and r['rows']==want,'BTD hash/count mismatch');return dict(path=entry['path'],role=entry['role'],**r)
def fail_walk(e):raise e
def inventory(root):
    need(root.is_dir(),'missing pack root');files=[]
    for parent,dirs,names in os.walk(root,followlinks=False,onerror=fail_walk):
        for x in dirs:need(not (pathlib.Path(parent)/x).is_symlink(),'pack directory symlink')
        for x in names:
            if x.lower().endswith('.btd'):
                p=pathlib.Path(parent)/x;need(p.is_file() and not p.is_symlink(),'bad pack file');files.append(p.relative_to(root).as_posix())
    return sorted(files)
def run(manifest,sha,chunk=65536):
    base=manifest.parent;mb=read_pinned(manifest,sha);m=json.loads(mb);need(m['schema']==SCHEMA,'schema mismatch');ds,gs=candidate_arrays(base,m)
    root=path_at(base,m['pack_root']);entries=m['pack_files'];paths=[e['path'] for e in entries]
    need(len(entries)==strict_count(m['pack_file_count']) and len(set(paths))==len(paths),'manifest file count/duplicate')
    need(set(e['role'] for e in entries)<=set(('train','validation','sealed')) and {'train','validation'}<=set(e['role'] for e in entries),'invalid/missing roles')
    need(inventory(root)==sorted(paths),'unexpected/missing BTD');need(sum(strict_count(e['rows']) for e in entries)==strict_count(m['pack_rows']),'manifest total count')
    initial={p:snap(path_at(root,p).stat()) for p in paths}
    rr=[scan_pinned(path_at(root,e['path']),e,ds,gs,chunk) for e in entries]
    need(inventory(root)==sorted(paths) and initial=={p:snap(path_at(root,p).stat()) for p in paths},'pack inventory or file changed');need(read_pinned(manifest,sha)==mb,'manifest changed');dd,gg=candidate_arrays(base,m);need(np.array_equal(ds,dd) and np.array_equal(gs,gg),'candidate sets changed')
    t={k:sum(r[k] for r in rr) for k in ['rows','digest_hit_rows','gid_hit_rows','both_hit_rows','unique_overlap_rows']}
    return dict(schema=SCHEMA,manifest_sha256=sha,scope='listed frozen own pack only; not global holdout completeness',candidate_digests=m['candidate_digests'],candidate_gids=m['candidate_gids'],status='OVERLAP_HOLD' if t['unique_overlap_rows'] else 'NO_OVERLAP_KNOWN_FROZEN_SCOPE',pack_file_count=len(rr),totals=t,files=rr)
def main():
    a=argparse.ArgumentParser();a.add_argument('manifest',type=pathlib.Path);a.add_argument('sha256');a.add_argument('--chunk-rows',type=int,default=65536);q=a.parse_args()
    try:
        need(0<q.chunk_rows<=262144,'invalid chunk size');r=run(q.manifest,q.sha256,q.chunk_rows);print(json.dumps(r,sort_keys=True));return int(bool(r['totals']['unique_overlap_rows']))
    except (ValueError,TypeError,KeyError,OSError) as exc:
        print(json.dumps(dict(schema=SCHEMA,status='INVALID_NO_RELEASE',error=str(exc))),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
