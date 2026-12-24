#!/usr/bin/env python3
'''Private matched pack transfer with explicit scope. Never includes raw reserved FENs or labels.
Archive staging only; owner-private remote destination must be explicitly checked before upload.
'''
import argparse,hashlib,io,json,tarfile,gzip,os,tempfile
from pathlib import Path

def need(ok,msg):
 if not ok: raise ValueError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def raw(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def read(p):return json.loads(p.read_text())
def ti(name,size):
 x=tarfile.TarInfo(name);x.size=size;x.mode=0o600;x.mtime=0;return x

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pack',type=Path,required=True);p.add_argument('--pack-sha',required=True);p.add_argument('--cohort',type=Path,required=True);p.add_argument('--devval',type=Path,required=True);p.add_argument('--net',type=Path,required=True);p.add_argument('--converter',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();need(not a.out.exists(),'fresh destination')
 st=a.pack/'STATUS.json';need(sha(st)==a.pack_sha,'pack status SHA');s=read(st);need(s['status']=='COMPLETE_SF19_MATCHED_RESEARCH_PACKS_NOT_TRAIN_AUTHORIZED' and s['train']==100000 and s['development_validation']==5000 and not s['train_authorization'],'pack scope')
 c=a.cohort/'COHORT_RECEIPT.json';d=a.devval/'DEVVAL_RECEIPT.json';need(sha(c)==s['cohort_sha256'] and sha(d)==s['devval_sha256'],'source manifests');cr=read(c);vr=read(d);train=a.cohort/'TRAIN.jsonl';val=a.devval/'DEVVAL.jsonl';reserve=a.cohort/'REFERENCE_RESERVED.jsonl';need(sha(train)==cr['train_sha256'] and sha(val)==vr['devval_sha256'] and sha(reserve)==cr['reference_sha256'],'source bytes')
 # Only digest/game identifiers from the reserved set. No source FEN or score exported.
 rg=set();rk=set()
 with reserve.open() as f:
  for line in f:
   x=json.loads(line);rg.add(x['game_id']);rk.add(x['network_symmetry_sha256'])
 need(len(rk)==cr['reference_count'] and all(len(x)==64 for x in rk),'reserve exclusion identity')
 known={'status':'RESERVED_REFERENCE_DIGESTS_ONLY_NEVER_TRAIN','reference_source_sha256':cr['reference_sha256'],'position_sha256':sorted(rk),'game_ids':sorted(rg)}
 names=['A_classic40k','B_sf2500_rawcp','C_sf5000_rawcp','D_sf10000_rawcp','E_sf20000_rawcp'];files={'STATUS.json':st,'COHORT_RECEIPT.json':c,'DEVVAL_RECEIPT.json':d,'TRAIN.jsonl':train,'DEVVAL.jsonl':val,'warmstart/n7a-mirror-seed1.bnn':a.net,'warmstart/restore_quantized_grid.py':a.converter}
 need(sha(a.net)=='1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9','actual recovered A3 inference SHA');need(sha(a.converter)=='f44e45d112f2dba4675a16aeacc65dfb275d333ab8cad2315785c57fe7877b13','converter SHA')
 for name in names:
  m=s['manifests'][name];q=a.pack/name
  for fn,field in [('manifest.json','manifest_sha256'),('train-000.btd','train_sha256'),('validation-000.btd','validation_sha256')]:
   z=q/fn;need(sha(z)==m[field],'pack file checksum');files[f'packs/{name}/{fn}']=z
 virtual={'REFERENCE_DIGESTS_ONLY.json':raw(known)};hashes={n:{'sha256':sha(f),'bytes':f.stat().st_size} for n,f in files.items()};hashes.update({n:{'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)} for n,b in virtual.items()})
 receipt={'status':'PRIVATE_TRANSFER_RESEARCH_ONLY_NOT_TRAIN_AUTHORIZED','files':hashes,'source_status_sha256':a.pack_sha,'train':100000,'devval':5000,'arms':names,'sealed_reference_raw_included':False,'known_reference_digest_exclusions':len(rk),'full_holdouts_missing':8,'full_crosscloud_pending':True,'training_authorization':False,'warmstart':'historical early A3 Mirror N7-A; exact inference grid only, no original optimizer'}
 virtual['TRANSFER_MANIFEST.json']=raw(receipt)
 a.out.parent.mkdir(parents=True,exist_ok=True);fd,t=tempfile.mkstemp(prefix='.new-sf19-transfer-',dir=a.out.parent);tmp=Path(t)
 try:
  with os.fdopen(fd,'wb') as f:
   with gzip.GzipFile(filename='',mode='wb',fileobj=f,mtime=0,compresslevel=5) as gz:
    with tarfile.open(fileobj=gz,mode='w',format=tarfile.PAX_FORMAT) as tar:
     for n,b in sorted(virtual.items()):tar.addfile(ti(n,len(b)),io.BytesIO(b))
     for n,q in sorted(files.items()):
      with q.open('rb') as x:tar.addfile(ti(n,q.stat().st_size),x)
   f.flush();os.fsync(f.fileno())
  with tarfile.open(tmp,'r:gz') as tar:
   names2=[m.name for m in tar.getmembers()];need(len(names2)==len(set(names2)) and set(names2)==set(hashes)|{'TRANSFER_MANIFEST.json'} and all(m.isfile() for m in tar.getmembers()),'tar membership')
   for n,e in hashes.items():need(tar.getmember(n).size==e['bytes'] and hashlib.file_digest(tar.extractfile(n),'sha256').hexdigest()==e['sha256'],'archive readback')
   need(tar.extractfile('TRANSFER_MANIFEST.json').read()==virtual['TRANSFER_MANIFEST.json'],'manifest readback')
  os.link(tmp,a.out);manifestsha=hashlib.sha256(virtual['TRANSFER_MANIFEST.json']).hexdigest();r={'archive_sha256':sha(a.out),'archive_bytes':a.out.stat().st_size,'manifest_sha256':manifestsha,'status':receipt['status'],'file_count':len(hashes)+1,'crosscloud_pending':True,'local_readback_verified':True};a.out.with_suffix(a.out.suffix+'.receipt.json').open('x').write(json.dumps(r,sort_keys=True,indent=2)+'\n');print(json.dumps(r,sort_keys=True))
 finally:
  if tmp.exists():tmp.unlink()
if __name__=='__main__':main()
