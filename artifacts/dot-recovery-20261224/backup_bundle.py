#!/usr/bin/env python3
'''Stage and verify owner-private immutable Blackthink generation archives.
No network, no checkpoint deserialization, no deletion/overwrite of backups.
Remote storage and restore inference/resume remain explicitly separate.
'''
import argparse,gzip,hashlib,io,json,os,tarfile,tempfile
from pathlib import Path,PurePosixPath
from backup_manifest import create,hash_file

MANIFEST='MANIFEST.json'

def need(ok,msg):
 if not ok: raise ValueError(msg)

def canonical(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def sha_path(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def safe_name(n):
 p=PurePosixPath(n);need(n and not p.is_absolute() and '..' not in p.parts and '.' not in p.parts and '\\' not in n and ':' not in n and str(p)==n,'unsafe archive member')
 return n

def verify_archive(archive,expected_manifest_sha=None,expected_archive_sha=None):
 if expected_archive_sha:need(sha_path(archive)==expected_archive_sha,'archive SHA mismatch')
 with tarfile.open(archive,'r:gz') as t:
  members=t.getmembers();names=[safe_name(x.name) for x in members];need(len(names)==len(set(names)) and all(x.isfile() and not x.issym() and not x.islnk() for x in members),'nonregular/duplicate entry')
  need(MANIFEST in names,'missing manifest');mi=t.getmember(MANIFEST);need(0<mi.size<=2*1024*1024,'manifest size');raw=t.extractfile(mi).read();mh=hashlib.sha256(raw).hexdigest();m=json.loads(raw);need(raw==canonical(m) and m['schema']=='blackthink-private-backup-v1' and m['scope']=='private' and m['status']=='LOCAL_HASH_ONLY' and m['remote_restore_verified'] is False,'manifest format')
  if expected_manifest_sha:need(mh==expected_manifest_sha,'manifest SHA mismatch')
  entries=m['files'];need(len({e['name'] for e in entries})==len(entries) and set(names)=={MANIFEST}|{e['name'] for e in entries},'archive membership mismatch')
  for e in entries:
   x=t.getmember(e['name']);need(x.size==e['bytes'] and x.size>0,f"size mismatch {e['name']}");h=hashlib.file_digest(t.extractfile(x),'sha256').hexdigest();need(h==e['sha256'],f"SHA mismatch {e['name']}")
  need(sum(e['bytes'] for e in entries)==m['total_bytes'],'total mismatch')
 return {'status':'LOCAL_ARCHIVE_HASH_VERIFIED_ONLY','generation':m['generation'],'manifest_sha256':mh,'archive_sha256':sha_path(archive),'archive_bytes':archive.stat().st_size,'files':len(entries),'total_uncompressed_bytes':m['total_bytes'],'remote_restore_verified':False,'inference_restore_verified':False,'optimizer_resume_verified':False}

def info(name,size):
 x=tarfile.TarInfo(name);x.size=size;x.mode=0o600;x.uid=x.gid=0;x.uname=x.gname='';x.mtime=0;return x

def stage(root,spec,out):
 root=root.resolve();need(root.is_dir(),'source root');m=create(root,spec);raw=canonical(m);mh=hashlib.sha256(raw).hexdigest();out=out.resolve();out.mkdir(parents=True,exist_ok=True)
 for e in m['files']:need(safe_name(e['name'])!=MANIFEST,'reserved manifest filename')
 final=out/f"{m['generation']}.{mh}.tar.gz";need(not final.exists(),'backup already exists: use verify, never overwrite')
 fd,tmpname=tempfile.mkstemp(prefix='.blackthink-new-',suffix='.tar.gz',dir=out);tmp=Path(tmpname)
 try:
  with os.fdopen(fd,'wb') as file:
   with gzip.GzipFile(filename='',mode='wb',fileobj=file,mtime=0,compresslevel=6) as gz:
    with tarfile.open(fileobj=gz,mode='w',format=tarfile.PAX_FORMAT) as tar:
     tar.addfile(info(MANIFEST,len(raw)),io.BytesIO(raw))
     for e in m['files']:
      f=root/e['name'];need(hash_file(root,e['name'])=={'name':e['name'],'bytes':e['bytes'],'sha256':e['sha256']},'source changed')
      with f.open('rb') as inp:tar.addfile(info(e['name'],e['bytes']),inp)
   file.flush();os.fsync(file.fileno())
  receipt=verify_archive(tmp,mh);os.link(tmp,final) # refuses an existing path; atomic on same fs
  receipt['archive_name']=final.name
  with (out/(final.name+'.receipt.json')).open('x') as f:f.write(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
  return receipt
 finally:
  if tmp.exists():tmp.unlink() # only this invocation's temporary file, not any backup

def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True);a=sub.add_parser('stage');a.add_argument('--root',type=Path,required=True);a.add_argument('--spec',type=Path,required=True);a.add_argument('--out',type=Path,required=True);b=sub.add_parser('verify');b.add_argument('--archive',type=Path,required=True);b.add_argument('--manifest-sha');b.add_argument('--archive-sha');z=p.parse_args()
 r=stage(z.root,json.loads(z.spec.read_text()),z.out) if z.cmd=='stage' else verify_archive(z.archive,z.manifest_sha,z.archive_sha);print(json.dumps(r,sort_keys=True))
if __name__=='__main__':main()
