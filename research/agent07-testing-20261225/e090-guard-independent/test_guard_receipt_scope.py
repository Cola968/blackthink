"""Independent bounded E090 guard contract tests (synthetic files only).

Run against the exact root guard:
PYTHONPATH=day25-expansion/coordinator/library-archive-receipts OMP_NUM_THREADS=1 \
    python -B day25-expansion/agent07-v3-verify/e090-guard-independent/test_guard_receipt_scope.py

The non-tar / fabricated-PASS case is a documented LIMITATION: the read-only
guard does not itself produce a Library upload receipt, fetch a remote version,
or perform extraction. Its PASS_READ_ONLY is NOT proof that any such action
occurred. No real E090 path, model, archive, Library data, or deletion is used.
"""
import tempfile,pathlib,json,unittest,copy
from unittest.mock import patch
import verify_e090_guard as v

class TestGuardContract(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name).resolve()
  self.arch=self.root/'archive.tar.gz';self.down=self.root/'readback.tar.gz';self.loc=self.root/'local.json';self.orig=self.root/'manifest.json';self.rest=self.root/'restore.json'
  # Synthetic arbitrary bytes: no tar/extraction; guard intentionally tests evidence shape only.
  self.arch.write_bytes(b'not a tar');self.down.write_bytes(b'not a tar');self.h=v.sha(self.arch)
  manifest={}
  for i in range(20):
   name=f'model{i}.bin';p=self.root/name;p.write_bytes(bytes([i]));manifest[name]={'source':name,'size':1,'sha256':v.sha(p)}
  old={'archive':'archive.tar.gz','archive_sha256':self.h,'archive_bytes':9,'regular_members':20,'actual_full_extraction_members':20,'actual_member_sha_and_size_match':True,'originals_retained':True,'raw_data_in_archive':False,'manifest':manifest}
  self.loc.write_text(json.dumps(old))
  self.original={'filename':'archive.tar.gz','sha256':self.h,'size':9,'count':20,'members':[{'type':'file','link':None,'name':k,'size':m['size'],'sha256':m['sha256']}for k,m in manifest.items()]}
  self.restore={'archive_name':'archive.tar.gz','archive_sha256':self.h,'download_sha256':self.h,'archive_size':9,'actual_extraction':True,'all_member_paths_sizes_sha_verified':True,'extraction_verified':True,'result':'PASS','regular_count':20,'member_count':20,'hardlinks':0,'members':{k:m['sha256']for k,m in manifest.items()}}
  self.orig.write_text(json.dumps(self.original));self.rest.write_text(json.dumps(self.restore))
  self.ctx=patch.multiple(v,ARCHIVE='archive.tar.gz',LOCAL='local.json',ARCHIVE_SHA=self.h,LOCAL_SHA=v.sha(self.loc),ARCHIVE_SIZE=9);self.ctx.start();self.addCleanup(self.ctx.stop)
 def call(self):return v.guard(self.root,self.down,self.orig,self.rest)
 def test_receipt_only_pass_demonstrates_scope(self):
  """LIMITATION: accepted flags do not independently establish a native restore."""
  self.assertEqual(self.call()['status'],'PASS_READ_ONLY')
 def test_bad_restore_flags_fail(self):
  for key,val in [('actual_extraction',False),('extraction_verified',False),('all_member_paths_sizes_sha_verified',False),('result','FAIL'),('member_count',19),('hardlinks',1),('members',{})]:
   r=copy.deepcopy(self.restore);r[key]=val;self.rest.write_text(json.dumps(r))
   with self.assertRaises(ValueError):self.call()
 def test_bad_manifest_fail(self):
  for key,val in [('count',19),('size',10),('sha256','bad')]:
   a=copy.deepcopy(self.original);a[key]=val;self.orig.write_text(json.dumps(a))
   with self.assertRaises(ValueError):self.call()
 def test_bad_download_fail(self):
  self.down.write_bytes(b'wrong tar')
  with self.assertRaises(ValueError):self.call()
 def test_bad_original_fail(self):
  (self.root/'model0.bin').write_bytes(b'!')
  with self.assertRaises(ValueError):self.call()

if __name__=='__main__':unittest.main(verbosity=2)
