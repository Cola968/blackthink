"""Static/synthetic V3 direct binding tests. No real file writes or gate mutation."""
import pathlib,stat,types,unittest.mock as mock
import materialize_g4_prospective_production_gate_v3 as v
def run():
 root=pathlib.Path('/synthetic/H');up=root/'new-union'/'known-all-digests.u64';old=root/'old.u64';h='a'*64
 good=types.SimpleNamespace(st_mode=stat.S_IFREG|0o444,st_nlink=1,st_dev=7,st_ino=11,st_size=230000000,st_mtime_ns=1,st_ctime_ns=2)
 def check(st=good,link=False,p=up,raw=None,oldp=old,got=h):
  with mock.patch.object(pathlib.Path,'is_symlink',return_value=link),mock.patch.object(pathlib.Path,'lstat',return_value=st),mock.patch.object(pathlib.Path,'stat',return_value=types.SimpleNamespace(st_dev=7)),mock.patch.object(v,'sha',return_value=got):
   return v.direct_stat(root,p,str(p)if raw is None else raw,oldp,h)
 x=check();assert x['relative_path']=='new-union/known-all-digests.u64'and x['mode']=='0444'and x['inode']==11
 def reject(**kw):
  try:check(**kw)
  except AssertionError:pass
  else:raise AssertionError('unsafe direct path accepted: '+repr(kw))
 reject(st=types.SimpleNamespace(**dict(vars(good),st_mode=stat.S_IFREG|0o644)))
 reject(st=types.SimpleNamespace(**dict(vars(good),st_nlink=2)))
 reject(st=types.SimpleNamespace(**dict(vars(good),st_dev=8)))
 reject(st=types.SimpleNamespace(**dict(vars(good),st_mode=stat.S_IFDIR|0o444)))
 reject(link=True);reject(p=pathlib.Path('/outside/new-union/known-all-digests.u64'));reject(raw='/synthetic/H/alias/../new-union/known-all-digests.u64');reject(oldp=up);reject(p=root/'known-all-digests.u64');reject(got='b'*64)
 # gate_v2's actual checked() resolves parent / relative path and requires
 # is_relative_to(parent); this nested relative path retains containment.
 q=(root/x['relative_path']).resolve();assert q==up and q.is_relative_to(root)
 assert not (root/'../outside/known-all-digests.u64').resolve().is_relative_to(root)
 print('PASS direct nested path, regular 0444 single-link, alias/symlink/outside/old/writable/wrong inode-device/hash rejection; nested gate path containment')
if __name__=='__main__':run()
