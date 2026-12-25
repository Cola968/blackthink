import tempfile,unittest,json,hashlib
from pathlib import Path
import avg3_return as a
def h(b):return hashlib.sha256(b).hexdigest()
class Fixture(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name);self.root=self.base/'gen2-run';self.root.mkdir()
  self.old=a.M;self.addCleanup(setattr,a,'M',self.old)
  files={a.BNN:b'bnnsafe',a.PT:b'checkpoint',a.RUN+'/config.json':b'{}',**{a.RUN+f'/epoch-{i}.pt':b'ep'+str(i).encode() for i in [18,19,20]}}
  for r,b in files.items(): self.put(r,b)
  shards={'train.bin':b'A'*32,'validation.bin':b'B'*32}
  for r,b in shards.items():self.put(a.PK+'/'+r,b)
  pack={'format':'BTDATA1','record_bytes':32,'files':[{'file':r,'split':r.split('.')[0],'rows':1,'sha256':h(b)} for r,b in shards.items()]}
  mb=json.dumps(pack).encode();self.put(a.PK+'/manifest.json',mb)
  a.M={**self.old,'files':{r:h(b) for r,b in files.items()},'pack_manifests':{a.PK+'/manifest.json':h(mb)},'recipe':{}}
 def put(self,r,b):
  p=self.root/r;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
 def test_intake(self):
  rec,_=a.inspect(self.root);self.assertTrue(rec['exact_bnn_ready']);self.assertTrue(rec['model_only_export_ready']);self.assertFalse(rec['optimizer_resume_ready'])
 def test_wrong_net(self):
  self.put(a.BNN,b'wrong');rec,_=a.inspect(self.root);self.assertFalse(rec['exact_bnn_ready'])
 def test_wrong_shard(self):
  self.put(a.PK+'/train.bin',b'wrong');rec,_=a.inspect(self.root);self.assertFalse(rec['model_only_export_ready'])
 def test_backup_exact_no_overwrite(self):
  rec,s=a.inspect(self.root);dst=self.base/'backup';self.assertEqual(a.backup(self.root,dst,rec,s,True)['status'],'PASS')
  self.assertEqual(a.sha(dst/a.BNN),a.sha(self.root/a.BNN))
  with self.assertRaises(ValueError):a.backup(self.root,dst,rec,s,True)
 def test_inside_rejected(self):
  rec,s=a.inspect(self.root)
  with self.assertRaises(ValueError):a.backup(self.root,self.root/'backup',rec,s,False)
 def test_path_escape(self):
  with self.assertRaises(ValueError):a.child(self.root,'../no')
 def test_symlink_rejected(self):
  dest=self.root/'link';dest.symlink_to(self.base,target_is_directory=True)
  with self.assertRaises(ValueError):a.child(self.root,'link/other')
if __name__=='__main__':unittest.main()
