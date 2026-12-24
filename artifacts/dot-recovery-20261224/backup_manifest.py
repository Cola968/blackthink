"""Lightweight explicit-file SHA manifest, never uploads or loads checkpoint pickle."""
import argparse,hashlib,json,os,re
from pathlib import Path
REQUIRED={'model_checkpoint','inference_bnn','engine_identity','train_recipe','data_manifest','uci_options','match_results','restore_fixture','export_recipe'}
RESUME_ROLES={'resume_state','optimizer_state'} # optimizer may be inside the model checkpoint: explicitly declare.
def hash_file(root,name):
 p=Path(name);assert name and not p.is_absolute() and '..' not in p.parts and '.' not in p.parts and '\\' not in name
 f=root/p;assert f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(root.resolve())
 with f.open('rb') as fd:
  before=os.fstat(fd.fileno());h=hashlib.file_digest(fd,'sha256').hexdigest();after=os.fstat(fd.fileno())
 assert (before.st_size,before.st_mtime_ns,before.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino),'changing artifact'
 assert before.st_size>0
 return {'name':name,'sha256':h,'bytes':before.st_size}
def create(root,spec):
 assert re.fullmatch(r'[A-Za-z0-9._-]{1,100}',spec['generation']) and re.fullmatch(r'[0-9a-f]{40}',spec['git_commit'])
 entries=spec['entries'];roles={e['role'] for e in entries};assert REQUIRED<=roles;assert RESUME_ROLES<=roles or spec.get('resume_state_in_checkpoint') is True
 assert len({e['name'] for e in entries})==len(entries)
 files=sorted([{**hash_file(root,e['name']),'role':e['role']} for e in entries],key=lambda x:x['name'])
 return {'schema':'blackthink-private-backup-v1','generation':spec['generation'],'git_commit':spec['git_commit'],'scope':'private','files':files,'total_bytes':sum(x['bytes'] for x in files),'resume_state_in_checkpoint':spec.get('resume_state_in_checkpoint',False),'status':'LOCAL_HASH_ONLY','remote_restore_verified':False}
def verify(root,m):
 assert m['schema']=='blackthink-private-backup-v1';assert len({e['name'] for e in m['files']})==len(m['files'])
 for e in m['files']:
  h=hash_file(root,e['name']);assert h['bytes']==e['bytes'] and h['sha256']==e['sha256'],f"hash mismatch {e['name']}"
 assert sum(e['bytes'] for e in m['files'])==m['total_bytes'];return len(m['files'])
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['create','verify']);p.add_argument('--root',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--spec',type=Path);a=p.parse_args()
 if a.action=='create':
  assert a.spec and not a.manifest.exists();m=create(a.root,json.loads(a.spec.read_text()));f=a.manifest.open('x');f.write(json.dumps(m,sort_keys=True,indent=2)+'\n');f.close();print('LOCAL_HASH_ONLY',hash_file(a.manifest.parent,a.manifest.name)['sha256'])
 else:print('HASH_ONLY verified files:',verify(a.root,json.loads(a.manifest.read_text())))
