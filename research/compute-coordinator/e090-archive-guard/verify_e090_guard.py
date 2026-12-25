#!/usr/bin/env python3
"""Read-only exact E090 archive guard. Never removes files."""
import argparse,hashlib,json,stat
from pathlib import Path,PurePosixPath
ARCHIVE='day25-expansion/agent01-nnue/RESEARCH-ONLY-E090-FULL-MODEL-CHECKPOINT-BACKUP.tar.gz'
LOCAL='day25-expansion/agent01-nnue/e081-night-h512/E090-LOCAL-ARCHIVE-RECEIPT.json'
ARCHIVE_SHA='ad2f40125a4740d7206a3beb536ea75bd3d9212e7036a6b03cf5c5fb9014e857'
LOCAL_SHA='3f9507772040f88103e653ad5ab037f8c19fbb65a36ae211043a40e2e2409a76'
ARCHIVE_SIZE=156164740

def need(ok,msg):
 if not ok: raise ValueError(msg)

def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()

def plain(path):
 try:
  p=path.absolute();s=p.lstat()
  need(p.resolve(strict=True)==p and stat.S_ISREG(s.st_mode),f'not canonical regular file: {p}')
  return p,s
 except (OSError,RuntimeError) as exc:raise ValueError(f'not canonical regular file: {path}') from exc

def identity(s):return s.st_dev,s.st_ino

def canonical_rel(s):
 p=PurePosixPath(s);need(bool(p.parts) and not p.is_absolute() and '..' not in p.parts and str(p)==s,'unsafe name');return p

def verify_originals(root,archive,download,manifest):
 root=root.absolute();need(root.resolve(strict=True)==root,'unsafe workspace root')
 a,sa=plain(archive);d,sd=plain(download);ids={identity(sa),identity(sd)}
 need(len(ids)==2,'download aliases archive')
 for name,row in manifest.items():
  canonical_rel(name);rel=canonical_rel(row['source']);p,s=plain(root/rel)
  need(p.is_relative_to(root) and identity(s) not in ids,'unsafe original alias')
  ids.add(identity(s));need(s.st_size==row['size'] and sha(p)==row['sha256'],f'original mismatch: {name}')
  need(identity(p.lstat())==identity(s) and p.stat().st_size==s.st_size,'original replaced')
 return len(manifest)

def guard(root,download,original_receipt,restored_receipt):
 archive,sa=plain(root/ARCHIVE);download,sd=plain(download);local,_=plain(root/LOCAL)
 need(sa.st_nlink==sd.st_nlink==1 and sa.st_size==sd.st_size==ARCHIVE_SIZE,'archive size/link mismatch')
 need(sha(local)==LOCAL_SHA,'local receipt digest mismatch');old=json.loads(local.read_text())
 need(old['archive']==ARCHIVE and old['archive_sha256']==ARCHIVE_SHA and old['archive_bytes']==ARCHIVE_SIZE and old['regular_members']==20 and old['actual_full_extraction_members']==20 and old['actual_member_sha_and_size_match'] is True and old['originals_retained'] is True and old['raw_data_in_archive'] is False,'local receipt schema mismatch')
 manifest=old['manifest'];need(len(manifest)==20,'manifest count')
 original=json.loads(plain(original_receipt)[0].read_text());restore=json.loads(plain(restored_receipt)[0].read_text())
 need(original['filename']==archive.name and original['sha256']==ARCHIVE_SHA and original['size']==ARCHIVE_SIZE and original['count']==20,'archive manifest identity')
 members=original['members'];need(len(members)==20 and len({m['name'] for m in members})==20 and all(m['type']=='file' and m['link'] is None for m in members),'only 20 regular files permitted')
 need({m['name']:(m['size'],m['sha256']) for m in members}=={n:(m['size'],m['sha256']) for n,m in manifest.items()},'local and fresh manifests mismatch')
 need(restore['archive_name']==archive.name and restore['archive_sha256']==restore['download_sha256']==ARCHIVE_SHA and restore['archive_size']==ARCHIVE_SIZE and restore['actual_extraction'] is True and restore['all_member_paths_sizes_sha_verified'] is True and restore['extraction_verified'] is True and restore['result']=='PASS' and restore['regular_count']==restore['member_count']==20 and restore['hardlinks']==0 and restore['members']=={n:m['sha256'] for n,m in manifest.items()},'actual verified extraction receipt mismatch')
 need(sha(archive)==sha(download)==ARCHIVE_SHA,'whole archive digest mismatch')
 checked=verify_originals(root,archive,download,manifest)
 need(checked==20 and sha(archive)==ARCHIVE_SHA and identity(archive.lstat())==identity(sa) and identity(download.lstat())==identity(sd),'source changed during guard')
 return {'schema':'E090_REDUNDANT_ARCHIVE_READ_ONLY_GUARD_V1','status':'PASS_READ_ONLY','members':checked,'original_archive_sha256':ARCHIVE_SHA,'restored_archive_sha256':ARCHIVE_SHA,'local_receipt_sha256':LOCAL_SHA,'original_manifest_sha256':sha(original_receipt),'restore_receipt_sha256':sha(restored_receipt),'allocated_bytes':sa.st_blocks*512,'action':'none'}

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--download',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--restore',type=Path,required=True);a=p.parse_args();print(json.dumps(guard(a.root,a.download,a.manifest,a.restore),sort_keys=True))
